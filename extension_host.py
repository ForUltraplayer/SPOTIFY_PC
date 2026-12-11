# @file extension_host.py
# @brief Start the Myspoti extension runner on demand, relay its API to the Spotify page and serve the audio it finds.
import base64
import binascii
from email.message import Message
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import wmf_aac

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'ivLyricsHangul' / 'extensions'
# Base codecs <audio> plays directly; "aac" is added dynamically when CEF plays AAC natively or CEF plays WAV and WMF
# AAC decoding is available. When MSE AAC is unavailable while "aac" is enabled for progressive playback, manifestCodecs
# omits "aac" so the runner skips fMP4 DASH AAC and falls back to the next source. DASH manifests play FLAC or Opus in
# fragmented MP4 (see dash_plan); transform enables the runner's PatternedBlowfish decryption relay (/v1/media/{token}).
BASE_CODECS = ('flac', 'opus', 'mp3', 'vorbis')
ACCEPT = {'codecs': list(BASE_CODECS), 'manifest': True, 'transform': True}
MEDIA_TOKEN = re.compile(r'[A-Za-z0-9_-]{1,64}')
STRIP_STREAM_KEYS = frozenset(('url', 'headers', 'manifest', 'mediaToken', 'keyHex', 'ivHex', 'transform'))
AAC_CODECS = frozenset(('aac', 'mp4a', 'aac-lc', 'he-aac'))
AAC_MIMES = frozenset(('audio/aac', 'audio/x-aac', 'audio/aacp', 'audio/x-m4a', 'audio/m4a', 'audio/mp4'))
WAV_CACHE_KEEP = 2
WAV_CACHE_MAX_BYTES = 128 * 1024 * 1024
# The runner's API the page may reach through the helper, by method; {id} is an extension id.
FORWARD = {
    'GET': ('/v1/health', '/v1/extensions', '/v1/order', '/v1/session', '/v1/attempts/latest', '/v1/store',
            '/v1/store/downloads'),
    'POST': ('/v1/install/preview', '/v1/install/confirm', '/v1/order', '/v1/audio', '/v1/audio/pick',
             '/v1/audio/again', '/v1/audio/scan', '/v1/attempts/note', '/v1/session', '/v1/store/repos', '/v1/store/install'),
}
SCAN_ID = re.compile(r'[A-Za-z0-9_-]{1,64}')
# The only queries passed on: a song id for its last attempt, the store's Refresh, a GitHub repository for its download count.
QUERIES = {
    '/v1/attempts/latest': re.compile(r'track=[^&]*'),
    '/v1/store': re.compile(r'force=1'),
    '/v1/store/downloads': re.compile(r'repo=[A-Za-z0-9_.-]{1,100}(?:/|%2F)[A-Za-z0-9_.-]{1,100}'),
}
# Seconds the runner may take: reading the store (indexes, the hosts' searches, manifests) and downloading a package, from it or an address.
TIMEOUTS = {'/v1/store': 120, '/v1/store/install': 120, '/v1/install/preview': 120}
EXTENSION_ACTIONS = ('enabled', 'settings', 'remove', 'update')
# An extension id as the manifest allows it (Manifest.kt).
EXTENSION_ID = re.compile(r'[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+')
# Seconds to wait before each new start after a failed one; past the last, that wait goes on.
RETRY_AFTER = (5, 30, 120, 1800)
# A runner that ends within this many seconds of its start counts as a failed start.
STABLE_AFTER = 60
MEDIA_REDIRECTS = 5
MEDIA_KEEP = 64
CHUNK = 64 * 1024
# A DASH manifest as the engine takes it (AudioStream.parse: at most 1 MB of base64), and what the helper plays of it:
# one static period, FLAC or Opus in MP4 (what Spotify's MediaSource takes), a SegmentTemplate with a SegmentTimeline or a
# fixed duration. Tidal-family sources answer a SegmentTimeline with $Number$ and absolute https addresses (measured).
DASH_MAX = 1024 * 1024
DASH_SEGMENTS = 5000
DASH_HOSTS = 4
DASH_URL = 4096
DASH_CODECS = ('flac', 'opus')
DASH_MARK = re.compile(r'\$(RepresentationID|Number|Bandwidth|Time)(?:%0([1-9])d)?\$|\$\$')
ISO_DURATION = re.compile(r'P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?')


class RunnerUnavailable(RuntimeError):
    pass


class DashRefused(ValueError):
    """A manifest the helper does not play; the message says why (for the attempt's note)."""


def default_command(app_version):
    """(command, folder to start it in) of the bundled runtime and jar, or HANGUL_EXT_JAVA / HANGUL_EXT_JAR on a
    development PC; (None, None) when they are missing."""
    java = Path(os.environ.get('HANGUL_EXT_JAVA') or ROOT / 'ext-runtime' / 'bin' / 'java.exe')
    jar = Path(os.environ.get('HANGUL_EXT_JAR') or ROOT / 'extensions' / 'extensions-pc.jar')
    if not java.is_file() or not jar.is_file():
        return None, None
    # Java reads its command line in the Windows code page: a path with letters outside it arrives as "?". The jar
    # is named from its own folder and the data folder goes in HANGUL_EXT_DATA, so no path is on the command line.
    # UTF-8 keeps the log readable when it is kept; the reader never decodes it.
    return [str(java), '-Xss2m', '-Dstdout.encoding=UTF-8', '-jar', jar.name, '--app-version', app_version], jar.parent


def auth_window():
    """The sign-in window the runner opens for `myspoti.auth.open` (webview-auth.ps1 of the installation, or
    HANGUL_EXT_AUTH on a development PC); None when it is missing."""
    path = Path(os.environ.get('HANGUL_EXT_AUTH') or ROOT / 'webview-auth.ps1')
    return path if path.is_file() else None


def public_host(host):
    """Whether every address [host] resolves to is a public one (no loopback, private, link-local or reserved)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError:
        return False
    addresses = {ipaddress.ip_address(info[4][0].split('%')[0]) for info in infos}
    return bool(addresses) and all(a.is_global and not a.is_multicast for a in addresses)


class MediaRedirects(urllib.request.HTTPRedirectHandler):
    """Follows a source's redirects as the Android player does (ExtensionMediaHttp): a few at most, never from https
    to http, never to an address on this computer or network, and the extension's headers only to the same host."""
    max_redirections = MEDIA_REDIRECTS

    def __init__(self, extension_headers, check_host=public_host):
        self.extension_headers = {k.lower() for k in extension_headers}
        self.check_host = check_host

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urllib.parse.urlsplit(req.full_url), urllib.parse.urlsplit(newurl)
        if new.scheme not in ('https', 'http') or (old.scheme == 'https' and new.scheme == 'http') \
                or not new.hostname or not self.check_host(new.hostname):
            return None
        request = super().redirect_request(req, fp, code, msg, headers, newurl)
        if request is not None and (old.hostname, old.port) != (new.hostname, new.port):
            for name in [k for k in request.headers if k.lower() in self.extension_headers and k.lower() != 'range']:
                del request.headers[name]
        return request


def _local(node):
    return node.tag.rpartition('}')[2]


def _child(node, name):
    return next((c for c in node if _local(c) == name), None)


def _children(node, name):
    return [c for c in node if _local(c) == name]


def _whole(value, low, high, what):
    if value is None or not re.fullmatch(r'-?\d{1,15}', value.strip()) or not low <= int(value) <= high:
        raise DashRefused(f'{what} is not a number from {low} to {high}')
    return int(value)


def _seconds(value):
    """The seconds of an ISO 8601 duration ("PT4M11.573S"); None when absent or not one."""
    match = ISO_DURATION.fullmatch((value or '').strip())
    if not match or not any(match.groups()):
        return None
    days, hours, minutes, seconds = match.groups()
    return int(days or 0) * 86400 + int(hours or 0) * 3600 + int(minutes or 0) * 60 + float(seconds or 0)


def dash_plan(manifest, check_host=public_host):
    """What the page needs to play an audio-source's DASH manifest (base64 MPD), and the addresses it stands for:
    ({mime, durationMs, segments: [{t, d}] in seconds}, {init, url(i), count}). The manifest is the extension's,
    untrusted: DashRefused for anything else than the forms above, a DOCTYPE or entity, more than DASH_SEGMENTS
    segments, an address that is not http(s) once its BaseURLs are applied, or a host check_host refuses."""
    try:
        # As the engine reads it (Java's MIME decoder): characters outside base64 are skipped.
        raw = base64.b64decode(re.sub(r'[^A-Za-z0-9+/=]', '', manifest))
        text = raw.decode('utf-8-sig')
    except (binascii.Error, UnicodeDecodeError):
        raise DashRefused('not a base64 UTF-8 manifest')
    if len(raw) > DASH_MAX:
        raise DashRefused('over 1 MB')
    # No DOCTYPE, so no entity can be declared (or expanded); CDATA has no place in an MPD either.
    if re.search(r'<!(?!--)', text):
        raise DashRefused('a DOCTYPE, entity or CDATA section')
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise DashRefused('not XML')
    if _local(root) != 'MPD' or root.get('type', 'static') != 'static':
        raise DashRefused('not a static MPD (a live one is not played)')
    periods = _children(root, 'Period')
    if len(periods) != 1:
        raise DashRefused(f'{len(periods)} periods, one is played')
    period = periods[0]
    total = _seconds(period.get('duration')) or _seconds(root.get('mediaPresentationDuration'))
    candidates = []
    for adaptation in _children(period, 'AdaptationSet'):
        for representation in _children(adaptation, 'Representation'):
            mime = (representation.get('mimeType') or adaptation.get('mimeType') or '').strip().lower()
            codec = (representation.get('codecs') or adaptation.get('codecs') or '').strip().lower()
            if mime == 'audio/mp4' and codec in DASH_CODECS:
                bandwidth = representation.get('bandwidth', '0').strip()
                candidates.append((int(bandwidth) if bandwidth.isdigit() else 0, adaptation, representation, codec))
    if not candidates:
        raise DashRefused('no FLAC or Opus audio in MP4')
    _, adaptation, representation, codec = max(candidates, key=lambda c: c[0])
    levels = (period, adaptation, representation)
    templates = [t for t in (_child(n, 'SegmentTemplate') for n in levels) if t is not None]
    if not templates:
        raise DashRefused('no SegmentTemplate (a SegmentList or SegmentBase is not played)')
    # A lower level's SegmentTemplate takes the attributes and the timeline of the levels above it.
    attributes, timeline = {}, None
    for template in templates:
        attributes.update(template.attrib)
        timeline = _child(template, 'SegmentTimeline') if _child(template, 'SegmentTimeline') is not None else timeline
    base = ''
    for node in (root, *levels):
        address = (getattr(_child(node, 'BaseURL'), 'text', None) or '').strip()
        if len(address) > DASH_URL:
            raise DashRefused('a BaseURL over 4096 characters')
        if address:
            base = urllib.parse.urljoin(base, address)
    timescale = _whole(attributes.get('timescale', '1'), 1, 10 ** 9, 'timescale')
    first = _whole(attributes.get('startNumber', '1'), 0, 10 ** 9, 'startNumber')
    init, media = attributes.get('initialization'), attributes.get('media')
    if not init or not media:
        raise DashRefused('no initialization or media address')
    starts, durations = [], []
    if timeline is not None:
        at = 0
        entries = _children(timeline, 'S')
        for index, entry in enumerate(entries):
            d = _whole(entry.get('d'), 1, 10 ** 12, 'S@d')
            if entry.get('t') is not None:
                at = _whole(entry.get('t'), 0, 10 ** 15, 'S@t')
            repeat = _whole(entry.get('r', '0'), -1, DASH_SEGMENTS, 'S@r')
            if repeat == -1:
                # Repeats up to the end of the period: only for the last entry, with a known length.
                if index != len(entries) - 1 or total is None:
                    raise DashRefused('an open repeat without a known end')
                repeat = max(0, math.ceil((total * timescale - at) / d - 1e-9) - 1)
            if len(starts) + repeat + 1 > DASH_SEGMENTS:
                raise DashRefused(f'over {DASH_SEGMENTS} segments')
            for _ in range(repeat + 1):
                starts.append(at)
                durations.append(d)
                at += d
    elif attributes.get('duration'):
        d = _whole(attributes['duration'], 1, 10 ** 12, 'duration')
        if total is None:
            raise DashRefused('a fixed segment duration without a known length')
        length = round(total * timescale)
        count = math.ceil(length / d - 1e-9)
        if not 0 < count <= DASH_SEGMENTS:
            raise DashRefused(f'over {DASH_SEGMENTS} segments')
        starts = [i * d for i in range(count)]
        durations = [d] * (count - 1) + [length - d * (count - 1)]
    else:
        raise DashRefused('no SegmentTimeline or segment duration')
    if not starts:
        raise DashRefused('no segment')
    values = {'RepresentationID': representation.get('id'), 'Bandwidth': representation.get('bandwidth')}
    for template in (init, media):
        if '$' in DASH_MARK.sub('', template):
            raise DashRefused('an address template with an unknown $ identifier')

    def fill(template, number=None, time=None):
        def one(match):
            if match.group(0) == '$$':
                return '$'
            value = {**values, 'Number': number, 'Time': time}[match.group(1)]
            if value is None:
                raise DashRefused(f'${match.group(1)}$ without a value')
            return str(value).zfill(int(match.group(2) or 0))
        address = urllib.parse.urljoin(base, DASH_MARK.sub(one, template))
        parts = urllib.parse.urlsplit(address)
        if parts.scheme not in ('https', 'http') or not parts.hostname or len(address) > DASH_URL:
            raise DashRefused('an address that is not http(s)')
        return address

    init_url = fill(init)
    url = lambda i: fill(media, first + i, starts[i])
    hosts = {urllib.parse.urlsplit(u).hostname for u in (init_url, *map(url, range(len(starts))))}
    if len(hosts) > DASH_HOSTS or not all(check_host(h) for h in hosts):
        raise DashRefused('an address on this computer or network')
    page = {'mime': f'audio/mp4; codecs="{codec}"', 'durationMs': round(sum(durations) * 1000 / timescale),
            'segments': [{'t': (s - starts[0]) / timescale, 'd': d / timescale} for s, d in zip(starts, durations)]}
    return page, {'init': init_url, 'url': url, 'count': len(starts)}


def _is_aac_stream(stream):
    """Whether a progressive (non-DASH) stream carries AAC audio."""
    codec = str(stream.get('codec') or '').strip().lower()
    mime = str(stream.get('mimeType') or '').split(';')[0].strip().lower()
    return codec in AAC_CODECS or codec.startswith('mp4a.') or (not codec and mime in AAC_MIMES)


def _parse_byte_range(range_header, total):
    """Parse a single HTTP byte Range header against [total] bytes: ('full'|'partial'|'unsatisfiable', start, end)."""
    text = str(range_header or '').strip()
    if not text:
        return 'full', 0, total - 1
    if not text.lower().startswith('bytes='):
        return 'full', 0, total - 1
    spec = text[6:].strip()
    if not spec or ',' in spec:
        return 'full', 0, total - 1
    if total <= 0 or '-' not in spec:
        return 'unsatisfiable', None, None
    left, right = spec.split('-', 1)
    left, right = left.strip(), right.strip()
    if not left:
        if not right.isdigit():
            return 'unsatisfiable', None, None
        suffix = int(right)
        if suffix <= 0:
            return 'unsatisfiable', None, None
        return 'partial', max(0, total - suffix), total - 1
    if not left.isdigit():
        return 'unsatisfiable', None, None
    start = int(left)
    if start >= total:
        return 'unsatisfiable', None, None
    if not right:
        return 'partial', start, total - 1
    if not right.isdigit():
        return 'unsatisfiable', None, None
    end = int(right)
    if end < start:
        return 'unsatisfiable', None, None
    return 'partial', start, min(end, total - 1)


class _BytesMediaResponse:
    """In-memory HTTP-like response matching urllib/http.client for bridge.py's extension_media relay."""

    def __init__(self, status, headers, body=b''):
        self.status = status
        self.code = status
        msg = Message()
        if isinstance(headers, Message):
            for key, value in headers.items():
                msg[key] = value
        elif isinstance(headers, dict):
            for key, value in headers.items():
                if value is not None:
                    msg[key] = str(value)
        self.headers = msg
        self._body = memoryview(body)
        self._offset = 0

    def read(self, size=-1):
        if self._offset >= len(self._body):
            return b''
        if size is None or size < 0:
            chunk = self._body[self._offset:].tobytes()
            self._offset = len(self._body)
            return chunk
        chunk = self._body[self._offset:self._offset + size].tobytes()
        self._offset += len(chunk)
        return chunk

    def close(self):
        self._body = memoryview(b'')
        self._offset = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class _RunnerMediaResponse:
    """Owns both the http.client response and its loopback connection to the runner's /v1/media/{token} endpoint."""

    def __init__(self, connection, response):
        self._connection = connection
        self._response = response
        self.status = response.status
        self.code = response.status
        self.headers = response.headers

    def read(self, size=-1):
        return self._response.read(size)

    def close(self):
        try:
            self._response.close()
        finally:
            self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def _serve_wav_bytes(wav, range_header=None, method='GET'):
    """Build a 200, 206 or 416 audio/wav response for GET or HEAD from a decoded 16-bit PCM WAV buffer."""
    total = len(wav)
    kind, start, end = _parse_byte_range(range_header, total)
    headers = {'Content-Type': 'audio/wav', 'Accept-Ranges': 'bytes', 'Cache-Control': 'no-store'}
    if kind == 'unsatisfiable':
        headers['Content-Range'] = f'bytes */{total}'
        headers['Content-Length'] = '0'
        return _BytesMediaResponse(416, headers, b'')
    if kind == 'partial':
        length = end - start + 1
        headers['Content-Range'] = f'bytes {start}-{end}/{total}'
        headers['Content-Length'] = str(length)
        body = b'' if method == 'HEAD' else wav[start:end + 1]
        return _BytesMediaResponse(206, headers, body)
    headers['Content-Length'] = str(total)
    body = b'' if method == 'HEAD' else wav
    return _BytesMediaResponse(200, headers, body)


class ExtensionHost:
    def __init__(self, app_version='', data=DATA, command=None, cwd=None, clock=time.monotonic, start_timeout=20,
                 check_host=public_host, auth=auth_window, wmf_probe=None, aac_decoder=None):
        self.data = Path(data)
        self.auth = auth() if callable(auth) else auth
        self.command, self.cwd = (command, cwd) if command is not None else default_command(app_version)
        self.check_host = check_host
        self._wmf_probe = wmf_aac.probe_wmf_aac if wmf_probe is None else wmf_probe
        self._aac_decoder = wmf_aac.decode_aac_to_wav if aac_decoder is None else aac_decoder
        self._wmf_aac = None
        self._client_caps = {'nativeAac': False, 'wav': False, 'mseAac': False}
        self.started = 0.0
        self.clock = clock
        self.start_timeout = start_timeout
        self.lock = threading.Lock()
        self.process = None
        self.port = None
        self.token = None
        self.failures = 0
        self.next_try = 0.0
        self.media = {}
        self._wav_cache = {}
        self._wav_cache_bytes = 0
        self.media_lock = threading.Lock()

    def wmf_aac_available(self):
        """Cached probe of Windows Media Foundation AAC decoding availability (False on Windows N/KN without MFP)."""
        with self.media_lock:
            cached = self._wmf_aac
        if cached is not None:
            return cached
        try:
            probed = bool(self._wmf_probe())
        except Exception:
            probed = False
        with self.media_lock:
            if self._wmf_aac is None:
                self._wmf_aac = probed
            return self._wmf_aac

    def update_capabilities(self, caps):
        """Record the renderer's dynamically probed codec capabilities."""
        normalized = {
            'nativeAac': bool(caps.get('nativeAac')),
            'wav': bool(caps.get('wav')),
            'mseAac': bool(caps.get('mseAac')),
        }
        with self.media_lock:
            self._client_caps = normalized
        return dict(normalized)

    def capabilities(self):
        with self.media_lock:
            return dict(self._client_caps)

    def accept_for(self, caps=None):
        """Build the runner Accept policy from renderer capabilities and local WMF AAC availability."""
        effective = caps if isinstance(caps, dict) else self.capabilities()
        native_aac = bool(effective.get('nativeAac'))
        wav_ok = bool(effective.get('wav'))
        mse_aac = bool(effective.get('mseAac'))
        aac_ok = native_aac or (wav_ok and self.wmf_aac_available())
        codecs = list(BASE_CODECS) + (['aac'] if aac_ok else [])
        accept = {'codecs': codecs, 'manifest': True, 'transform': True}
        if accept['manifest'] and 'aac' in codecs and not mse_aac:
            accept['manifestCodecs'] = [c for c in codecs if c != 'aac']
        return accept

    def registry(self):
        try:
            value = json.loads((self.data / 'registry.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return []
        entries = value.get('extensions') if isinstance(value, dict) else None
        return [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []

    def needed(self):
        """An enabled extension gives audio or downloads: only then is the runner started for playback."""
        return any(e.get('enabled') and {'audio-source', 'download-source'} & set(e.get('hooks') or ()) for e in self.registry())

    def running(self):
        return self.process is not None and self.process.poll() is None

    def _failed(self):
        self.failures += 1
        self.next_try = self.clock() + RETRY_AFTER[min(self.failures, len(RETRY_AFTER)) - 1]

    def ensure(self):
        with self.lock:
            if self.running():
                if self.failures and self.clock() - self.started >= STABLE_AFTER:
                    self.failures = 0
                return self.port
            if self.process is not None:
                # It ended by itself after READY: one that does not stay up waits like one that never started.
                lived = self.clock() - self.started
                self._stop_locked()
                if lived < STABLE_AFTER:
                    self._failed()
            if self.command is None:
                raise RunnerUnavailable('runner-missing')
            if self.clock() < self.next_try:
                raise RunnerUnavailable('runner-failed')
            self.token = secrets.token_urlsafe(24)
            self.data.mkdir(parents=True, exist_ok=True)
            command = [*self.command, '--port', '0', '--token', self.token]
            try:
                # Bytes, not text: the runner's log is in the Windows code page, and one line that does not decode
                # would end the reader below, fill the pipe and stop the runner at its next log line.
                self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                                stderr=subprocess.DEVNULL, cwd=self.cwd,
                                                env=self._environment(),
                                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                self.started = self.clock()
                self.port = self._read_ready(self.process)
            except (OSError, RunnerUnavailable):
                self._stop_locked()
                self._failed()
                raise RunnerUnavailable('runner-failed')
            return self.port

    def _environment(self):
        """The runner's environment: the data folder and the sign-in window by name, never on Java's command line (it is
        read in the Windows code page); without the window the runner refuses sign-in pages."""
        environment = {k: v for k, v in os.environ.items() if k.upper() != 'HANGUL_EXT_AUTH'}
        environment['HANGUL_EXT_DATA'] = str(self.data)
        if self.auth is not None:
            environment['HANGUL_EXT_AUTH'] = str(self.auth)
        return environment

    def _read_ready(self, process):
        line = []

        def read():
            line.append(process.stdout.readline())
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        reader.join(self.start_timeout)
        text = (line[0] if line else b'').strip()
        if not text.startswith(b'READY '):
            raise RunnerUnavailable('runner-failed')
        # The runner keeps writing its log to stdout; drain it so the pipe never fills and blocks it.
        threading.Thread(target=lambda: [None for _ in iter(lambda: process.stdout.read(CHUNK), b'')], daemon=True).start()
        return int(text.split()[1])

    def stop(self):
        with self.lock:
            self._stop_locked()

    def _stop_locked(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        if self.process is not None and self.process.stdout is not None:
            self.process.stdout.close()
        self.process = None
        self.port = None
        with self.media_lock:
            self._wav_cache.clear()
            self._wav_cache_bytes = 0

    def call(self, method, path, body=None, timeout=None):
        """(status, JSON) of the runner's [path]; RunnerUnavailable when it cannot be started or does not answer."""
        timeout = timeout or TIMEOUTS.get(path.partition('?')[0], 25)
        port = self.ensure()
        data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
        # http.client, not urllib: urllib sends `Connection: close`, and with it AdGuard's local filtering resets or
        # stalls the answers, large ones most (2026-11-03, measured: the same requests without the header all came back).
        # The runner is on this computer, so no system or environment proxy is used either.
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
        try:
            connection.request(method, path, body=data, headers={'X-Hangul-Token': self.token, 'Content-Type': 'application/json'})
            response = connection.getresponse()
            status, raw = response.status, response.read()
        except (OSError, http.client.HTTPException):
            raise RunnerUnavailable('runner-no-answer')
        finally:
            connection.close()
        try:
            return status, json.loads(raw or b'{}')
        except ValueError:
            if status >= 400:
                return status, {'error': 'runner-error'}
            raise RunnerUnavailable('runner-no-answer')

    def allowed(self, method, path):
        """The runner path the page may reach, or None."""
        base, _, query = path.partition('?')
        if base in FORWARD.get(method, ()):
            if not query:
                return base
            allowed = QUERIES.get(base)
            return path if method == 'GET' and allowed and allowed.fullmatch(query) else None
        if query:
            return None
        parts = base.split('/')
        if method == 'POST' and len(parts) == 5 and parts[1:3] == ['v1', 'extensions'] and parts[4] in EXTENSION_ACTIONS \
                and EXTENSION_ID.fullmatch(parts[3]):
            return base
        if method == 'GET' and len(parts) == 5 and parts[1:4] == ['v1', 'audio', 'scan'] and SCAN_ID.fullmatch(parts[4]):
            return base
        if method == 'POST' and len(parts) == 6 and parts[1:4] == ['v1', 'audio', 'scan'] and parts[5] == 'cancel' \
                and SCAN_ID.fullmatch(parts[4]):
            return base
        return None

    def _wrap_audio(self, payload, track_id=None, attempt_id=None, attempt=None, caps=None):
        """Replace upstream media url/headers/manifest/mediaToken with a helper media token so upstream secrets never reach the page."""
        stream = payload.get('stream') if isinstance(payload, dict) and payload.get('found') else None
        if not isinstance(stream, dict):
            return payload
        kept = {k: v for k, v in stream.items() if k not in STRIP_STREAM_KEYS}
        base_attempt = attempt if isinstance(attempt, dict) else payload.get('attempt')
        effective_caps = caps if isinstance(caps, dict) else self.capabilities()
        native_aac = bool(effective_caps.get('nativeAac'))

        def refuse(reason, prefix='Audio stream not played: '):
            updated_attempt = self._note_refused(track_id, reason, attempt_id=attempt_id, attempt=base_attempt, prefix=prefix)
            return {**payload, 'found': False, 'reason': 'not-playable', 'stream': None, 'attempt': updated_attempt}

        if stream.get('transformed') is True:
            if isinstance(stream.get('manifest'), str) and stream['manifest']:
                return refuse('manifest with transform is not supported', prefix='Transformed stream not played: ')
            runner_token = stream.get('mediaToken')
            if not isinstance(runner_token, str) or not MEDIA_TOKEN.fullmatch(runner_token):
                return refuse('missing or invalid mediaToken', prefix='Transformed stream not played: ')
            transcode_aac = False
            if _is_aac_stream(stream) and not native_aac:
                if not (bool(effective_caps.get('wav')) and self.wmf_aac_available()):
                    return refuse('AAC decoding is unavailable on this PC')
                transcode_aac = True
            media_id = self.register({**stream, 'runner_token': runner_token, 'transcode_aac': transcode_aac})
            return {**payload, 'stream': {**kept, 'media': '/ext/media/' + media_id}}

        if isinstance(stream.get('manifest'), str):
            # A DASH answer: the page gets the segment plan and one helper address; the segments' addresses stay here.
            try:
                dash, entry = dash_plan(stream['manifest'], self.check_host)
            except DashRefused as refusal:
                return refuse(str(refusal), prefix='DASH manifest not played: ')
            return {**payload, 'stream': {**kept, 'dash': dash, 'media': '/ext/media/' + self.register({**stream, 'dash': entry})}}

        if isinstance(stream.get('url'), str) and stream['url']:
            transcode_aac = False
            if _is_aac_stream(stream) and not native_aac:
                if not (bool(effective_caps.get('wav')) and self.wmf_aac_available()):
                    return refuse('AAC decoding is unavailable on this PC')
                transcode_aac = True
            return {**payload, 'stream': {**kept, 'media': '/ext/media/' + self.register({**stream, 'transcode_aac': transcode_aac})}}

        return {**payload, 'stream': kept}

    def relay(self, method, path, body=None):
        """Forward a page request; audio answers (including async scan snapshots) get a helper media address instead of the source's."""
        caps = None
        if method == 'POST' and path in ('/v1/audio', '/v1/audio/pick', '/v1/audio/again', '/v1/audio/scan') and isinstance(body, dict):
            raw_caps = body.get('capabilities')
            if isinstance(raw_caps, dict):
                caps = self.update_capabilities(raw_caps)
            body = {k: v for k, v in body.items() if k != 'capabilities'}
            body['accept'] = self.accept_for(caps)
        status, value = self.call(method, path, body)
        if not isinstance(value, dict):
            return status, value
        track_id = body.get('track', {}).get('id') if isinstance(body, dict) and isinstance(body.get('track'), dict) else None
        if path == '/v1/audio/scan' or path.startswith('/v1/audio/scan/'):
            audio = value.get('audio')
            if isinstance(audio, dict):
                scan_track = value.get('trackId') if isinstance(value.get('trackId'), str) else track_id
                attempt = value.get('attempt') if isinstance(value.get('attempt'), dict) else audio.get('attempt')
                attempt_id = attempt.get('id') if isinstance(attempt, dict) and isinstance(attempt.get('id'), int) else None
                wrapped = self._wrap_audio(audio, track_id=scan_track, attempt_id=attempt_id, attempt=attempt, caps=caps)
                if not wrapped.get('found'):
                    updated_attempt = wrapped.get('attempt') if isinstance(wrapped.get('attempt'), dict) else attempt
                    items = value.get('items')
                    if isinstance(items, list):
                        refused_ext = audio.get('extension') if isinstance(audio.get('extension'), str) else None
                        cleaned_items = [
                            ({**item, 'chosen': False}
                             if isinstance(item, dict) and item.get('chosen') and (refused_ext is None or item.get('id') == refused_ext)
                             else item)
                            for item in items
                        ]
                        value = {**value, 'found': False, 'audio': None, 'reason': wrapped.get('reason') or 'not-playable',
                                 'attempt': updated_attempt, 'items': cleaned_items}
                    else:
                        value = {**value, 'found': False, 'audio': None, 'reason': wrapped.get('reason') or 'not-playable',
                                 'attempt': updated_attempt}
                else:
                    value = {**value, 'audio': wrapped}
            return status, value
        attempt = value.get('attempt')
        attempt_id = attempt.get('id') if isinstance(attempt, dict) and isinstance(attempt.get('id'), int) else None
        return status, self._wrap_audio(value, track_id=track_id, attempt_id=attempt_id, attempt=attempt, caps=caps)

    def _note_refused(self, track_id, reason, attempt_id=None, attempt=None, prefix='DASH manifest not played: '):
        """Why a stream or manifest was not played, on its attempt ("Why this source?"); Spotify plays the song."""
        open_note = {'ok': False, 'ms': 0, 'error': prefix + reason}
        local_attempt = ({**attempt, 'open': open_note, 'fallback': 'Spotify'}
                         if isinstance(attempt, dict)
                         else {'open': open_note, 'fallback': 'Spotify'})
        if not isinstance(track_id, str) or not track_id:
            return local_attempt
        payload = {'trackId': track_id, 'fallback': 'Spotify', 'open': open_note}
        if isinstance(attempt_id, int) and attempt_id > 0:
            payload['attemptId'] = attempt_id
        try:
            # Short: the page waits on this answer, and the note is only the reason shown later.
            status, body = self.call('POST', '/v1/attempts/note', payload, timeout=3)
            if status == 200 and isinstance(body, dict) and isinstance(body.get('attempt'), dict):
                return body['attempt']
        except RunnerUnavailable:
            pass
        return local_attempt

    def _evict_wav_locked(self, media):
        old = self._wav_cache.pop(media, None)
        if old is not None:
            self._wav_cache_bytes -= len(old)

    def _put_wav_cache(self, media, wav):
        if len(wav) > WAV_CACHE_MAX_BYTES:
            return
        with self.media_lock:
            if media not in self.media:
                return
            self._evict_wav_locked(media)
            self._wav_cache[media] = wav
            self._wav_cache_bytes += len(wav)
            while len(self._wav_cache) > WAV_CACHE_KEEP or self._wav_cache_bytes > WAV_CACHE_MAX_BYTES:
                oldest = next(iter(self._wav_cache))
                if oldest == media:
                    break
                self._evict_wav_locked(oldest)

    def register(self, stream):
        """A helper address for a stream: its url, runner mediaToken, or a DASH plan's addresses (`dash`), with headers."""
        media = secrets.token_urlsafe(18)
        with self.media_lock:
            self.media[media] = {
                'url': stream.get('url') or '',
                'dash': stream.get('dash'),
                'headers': dict(stream.get('headers') or {}),
                'runner_token': stream.get('runner_token') or '',
                'transformed': bool(stream.get('transformed')),
                'mime_type': str(stream.get('mimeType') or ''),
                'codec': str(stream.get('codec') or '').strip().lower(),
                'transcode_aac': bool(stream.get('transcode_aac')),
                'decode_lock': threading.Lock(),
            }
            while len(self.media) > MEDIA_KEEP:
                evicted = next(iter(self.media))
                self.media.pop(evicted)
                self._evict_wav_locked(evicted)
        return media

    def _open_runner_media(self, runner_token, range_header=None, timeout=20, method='GET'):
        if not MEDIA_TOKEN.fullmatch(runner_token):
            raise LookupError('media-unknown')
        port = self.ensure()
        headers = {'X-Hangul-Token': self.token}
        if range_header:
            headers['Range'] = range_header
        # http.client on 127.0.0.1 without Connection: close (matches call() and avoids AdGuard loopback stalls).
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
        try:
            connection.request(method, '/v1/media/' + runner_token, headers=headers)
            response = connection.getresponse()
        except (OSError, http.client.HTTPException) as error:
            connection.close()
            raise OSError('runner-media-unreachable') from error
        return _RunnerMediaResponse(connection, response)

    def _open_url_media(self, url, entry_headers, range_header=None, timeout=20, method='GET'):
        if not url.startswith(('https://', 'http://')):
            raise LookupError('media-unknown')
        # The first request gets the same host rule as a redirect: never an address on this computer or network.
        host = urllib.parse.urlsplit(url).hostname
        if not host or not self.check_host(host):
            raise LookupError('media-refused')
        # Accept-Encoding is left out: the relay passes the body on as it comes and does not pass Content-Encoding.
        headers = {k: v for k, v in entry_headers.items() if k.lower() not in ('host', 'range', 'connection', 'accept-encoding')}
        opener = urllib.request.build_opener(MediaRedirects(headers, self.check_host))
        if range_header:
            headers['Range'] = range_header
        request = urllib.request.Request(url, headers=headers, method=method)
        try:
            return opener.open(request, timeout=timeout)
        except urllib.error.HTTPError as error:
            return error

    def _get_or_decode_wav(self, media, entry, timeout=20):
        with self.media_lock:
            cached = self._wav_cache.get(media)
            if cached is not None:
                # Touch LRU order so active playback stays resident while seeking.
                self._wav_cache[media] = self._wav_cache.pop(media)
                return 'wav', cached
        with entry['decode_lock']:
            with self.media_lock:
                cached = self._wav_cache.get(media)
                if cached is not None:
                    self._wav_cache[media] = self._wav_cache.pop(media)
                    return 'wav', cached
            if entry['runner_token']:
                upstream = self._open_runner_media(entry['runner_token'], range_header=None, timeout=timeout, method='GET')
            else:
                upstream = self._open_url_media(entry['url'], entry['headers'], range_header=None, timeout=timeout, method='GET')
            with upstream:
                status = upstream.status if hasattr(upstream, 'status') else upstream.code
                if status != 200:
                    pass_headers = {}
                    for name in ('Content-Type', 'Content-Range', 'Accept-Ranges'):
                        if upstream.headers.get(name):
                            pass_headers[name] = upstream.headers[name]
                    pass_headers['Content-Length'] = '0'
                    return 'upstream_error', _BytesMediaResponse(status, pass_headers, b'')
                buf = bytearray()
                limit = wmf_aac.MAX_INPUT_BYTES
                while chunk := upstream.read(CHUNK):
                    if len(buf) + len(chunk) > limit:
                        raise OSError('aac-input-too-large')
                    buf.extend(chunk)
                upstream_ct = upstream.headers.get('Content-Type') or entry['mime_type']
            try:
                wav = self._aac_decoder(bytes(buf), content_type=upstream_ct)
            except wmf_aac.WmfAacError as error:
                raise OSError('aac-decode-failed') from error
            self._put_wav_cache(media, wav)
            return 'wav', wav

    def open_media(self, media, range_header=None, timeout=20, part=None, method='GET'):
        """The source's response for a registered address (Range/HEAD passed on), a runner-decrypted /v1/media/{token},
        a WMF-decoded WAV stream, or a DASH address's part ('init' or segment index); LookupError when unknown."""
        verb = 'HEAD' if str(method or '').upper() == 'HEAD' else 'GET'
        with self.media_lock:
            entry = self.media.get(media)
        if not entry:
            raise LookupError('media-unknown')
        if entry.get('transcode_aac'):
            if part is not None:
                raise LookupError('media-unknown')
            kind, payload = self._get_or_decode_wav(media, entry, timeout=timeout)
            if kind == 'upstream_error':
                return payload
            return _serve_wav_bytes(payload, range_header=range_header, method=verb)
        if entry.get('runner_token'):
            if part is not None:
                raise LookupError('media-unknown')
            return self._open_runner_media(entry['runner_token'], range_header=range_header, timeout=timeout, method=verb)
        dash = entry.get('dash')
        if dash and part == 'init':
            url = dash['init']
        elif dash and isinstance(part, int) and 0 <= part < dash['count']:
            url = dash['url'](part)
        else:
            url = entry['url'] if not dash and part is None else ''
        return self._open_url_media(url, entry['headers'], range_header=range_header, timeout=timeout, method=verb)
