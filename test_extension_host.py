# @file test_extension_host.py
# @brief Verify the extension runner lifecycle, the relayed API, audio address rewriting and the media relay.
import http.server
import json
import os
from pathlib import Path
import sys
import tempfile
import textwrap
import threading
import unittest
from unittest import mock
import urllib.parse
import base64
import extension_host
from extension_host import ExtensionHost, RunnerUnavailable, ACCEPT, DASH_SEGMENTS, DashRefused, dash_plan

FAKE_RUNNER = textwrap.dedent('''
    import http.server, json, os, sys, time
    args = sys.argv[1:]
    token = args[args.index('--token') + 1]
    seen = []
    media_blobs = {
        'tok-flac-1': (b'fLaC' + bytes(range(256)) * 2, 'audio/flac'),
        'tok-aac-1': (b'FAKE-M4A-DECRYPTED-PAYLOAD', 'audio/mp4'),
    }
    media_errors = {'tok-401': 401, 'tok-403': 403, 'tok-404': 404, 'tok-410': 410, 'tok-502': 502}
    media_calls = []
    class H(http.server.BaseHTTPRequestHandler):
        # Keeps the connection like the runner's HttpServer: the helper ends it, never `Connection: close`.
        protocol_version = 'HTTP/1.1'
        def log_message(self, *a): pass
        def answer(self, code, value):
            data = json.dumps(value).encode()
            self.send_response(code); self.send_header('Content-Length', str(data and len(data) or 0)); self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(data)
        def serve_media(self, head=False):
            if self.headers.get('X-Hangul-Token') != token:
                return self.answer(401, {'error': 'token'})
            media_calls.append({'method': self.command, 'path': self.path, 'range': self.headers.get('Range'), 'connection': self.headers.get('Connection')})
            key = self.path[len('/v1/media/'):]
            if key in media_errors:
                code = media_errors[key]
                self.send_response(code); self.send_header('Content-Length', '0'); self.send_header('Cache-Control', 'no-store'); self.end_headers(); return
            entry = media_blobs.get(key)
            if not entry:
                self.send_response(404); self.send_header('Content-Length', '0'); self.send_header('Cache-Control', 'no-store'); self.end_headers(); return
            blob, ctype = entry
            total = len(blob)
            rng = self.headers.get('Range')
            if rng:
                spec = rng.split('=', 1)[1].strip()
                left, right = spec.split('-', 1)
                if not left:
                    suffix = int(right)
                    start, end = max(0, total - suffix), total - 1
                else:
                    start = int(left)
                    end = min(int(right), total - 1) if right else total - 1
                if start >= total or end < start:
                    self.send_response(416); self.send_header('Content-Range', f'bytes */{total}'); self.send_header('Content-Length', '0'); self.send_header('Cache-Control', 'no-store'); self.end_headers(); return
                part = blob[start:end + 1]
                self.send_response(206)
                self.send_header('Content-Type', ctype)
                self.send_header('Content-Range', f'bytes {start}-{end}/{total}')
                self.send_header('Content-Length', str(len(part)))
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                if not head:
                    self.wfile.write(part)
                return
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(total))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            if not head:
                self.wfile.write(blob)
        def do_HEAD(self):
            if self.path.startswith('/v1/media/'):
                return self.serve_media(head=True)
            self.answer(405, {'error': 'method'})
        def do_GET(self):
            if self.headers.get('X-Hangul-Token') != token: return self.answer(401, {'error': 'token'})
            if self.path.startswith('/v1/media/'):
                return self.serve_media(head=False)
            if self.path == '/v1/hang':
                time.sleep(5)
            if self.path == '/v1/audio/scan/scan-plain':
                return self.answer(200, {'scanId': 'scan-plain', 'trackId': 't1', 'status': 'done', 'total': 1, 'completed': 1,
                                         'items': [], 'found': True, 'attempt': {'id': 7},
                                         'audio': {'found': True, 'attempt': {'id': 7}, 'extension': 'x', 'name': 'X',
                                                   'stream': {'url': 'http://127.0.0.1:1/a.flac', 'headers': {'X-Key': 'secret'}, 'codec': 'flac'}},
                                         'reason': None, 'error': None})
            if self.path == '/v1/audio/scan/scan-legacy':
                return self.answer(404, {'error': 'unknown-scan'})
            self.answer(200, {'path': self.path, 'connection': self.headers.get('Connection'), 'seen': seen, 'mediaCalls': media_calls,
                              'args': args, 'data': os.environ.get('HANGUL_EXT_DATA'), 'auth': os.environ.get('HANGUL_EXT_AUTH')})
        def do_POST(self):
            if self.headers.get('X-Hangul-Token') != token: return self.answer(401, {'error': 'token'})
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])) or b'{}')
            seen.append(body)
            if self.path == '/v1/attempts/note':
                if body.get('trackId') == 'fail-note':
                    return self.answer(500, {'error': 'note-failed'})
                return self.answer(200, {'path': self.path, 'connection': self.headers.get('Connection'), 'body': body,
                                         'attempt': {'id': body.get('attemptId') or 99, 'trackId': body.get('trackId'), 'chosen': 'x',
                                                     'open': body.get('open'), 'fallback': body.get('fallback'), 'notedByRunner': True}})
            if self.path in ('/v1/audio', '/v1/audio/pick', '/v1/audio/again') and body.get('track', {}).get('transformed'):
                t = body['track']
                stream = {'transformed': True, 'mediaToken': t.get('mediaToken', 'tok-flac-1'),
                          'codec': t.get('codec', 'flac'), 'mimeType': t.get('mimeType', 'audio/flac'),
                          'bitDepth': 16, 'sampleRate': 44100, 'quality': 'FLAC · 16-bit · 44.1 kHz', 'expiresAt': 999,
                          'url': 'https://secret.cdn/raw.bin', 'headers': {'Authorization': 'Bearer leak'},
                          'keyHex': '00112233445566778899aabbccddeeff', 'ivHex': '0001020304050607',
                          'transform': {'kind': 'blowfish-cbc-pattern'}}
                if t.get('manifest'):
                    stream['manifest'] = t['manifest']
                return self.answer(200, {'found': True, 'extension': 'x', 'name': 'X', 'attempt': {'id': 21, 'chosen': 'x'}, 'stream': stream})
            if self.path == '/v1/audio' and body['track'].get('manifest'):
                return self.answer(200, {'found': True, 'extension': 'x', 'attempt': {'id': 11, 'chosen': 'x', 'open': None, 'fallback': None},
                                         'stream': {'url': '', 'manifest': body['track']['manifest'],
                                         'headers': {'X-Key': 'secret'}, 'codec': 'flac', 'quality': 'FLAC', 'expiresAt': 123}})
            if self.path == '/v1/audio':
                t = body['track']
                return self.answer(200, {'found': True, 'extension': 'x',
                                         'stream': {'url': t['url'], 'headers': {'X-Key': 'secret'},
                                                    'codec': t.get('codec', 'flac'), 'mimeType': t.get('mimeType', 'audio/flac')}})
            if self.path == '/v1/audio/scan' and body['track'].get('legacy'):
                return self.answer(404, {'error': 'not-found'})
            if self.path == '/v1/audio/scan' and body['track'].get('manifest'):
                return self.answer(200, {'scanId': 'scan-dash', 'trackId': body['track']['id'], 'status': 'done', 'total': 1, 'completed': 1,
                                         'items': [{'id': 'x', 'name': 'X', 'state': 'ok', 'outcome': 'found', 'detail': None, 'ms': 12, 'format': 'FLAC', 'chosen': True}],
                                         'found': True, 'attempt': {'id': 9, 'chosen': 'x', 'open': None, 'fallback': None},
                                         'audio': {'found': True, 'attempt': {'id': 9, 'chosen': 'x', 'open': None, 'fallback': None}, 'extension': 'x', 'name': 'X',
                                                   'stream': {'url': '', 'manifest': body['track']['manifest'], 'headers': {'X-Key': 'secret'}, 'codec': 'flac'}},
                                         'reason': None, 'error': None})
            if self.path == '/v1/audio/scan':
                return self.answer(200, {'scanId': 'scan-plain', 'trackId': body['track']['id'], 'status': 'running', 'total': 1, 'completed': 0,
                                         'items': [{'id': 'x', 'name': 'X', 'state': 'checking', 'outcome': None, 'detail': None, 'ms': 0, 'format': None, 'chosen': False}],
                                         'found': False, 'audio': None, 'attempt': None, 'reason': None, 'error': None})
            if self.path == '/v1/audio/scan/scan-plain/cancel':
                return self.answer(200, {'scanId': 'scan-plain', 'trackId': 't1', 'status': 'canceled', 'total': 1, 'completed': 0,
                                         'items': [], 'found': False, 'audio': None, 'attempt': None, 'reason': 'canceled', 'error': None})
            self.answer(200, {'path': self.path, 'connection': self.headers.get('Connection'), 'body': body})
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
    print('READY', server.server_port, flush=True)
    server.serve_forever()
''')


class Source(http.server.BaseHTTPRequestHandler):
    body = bytes(range(256)) * 40
    paths = []

    def log_message(self, *_):
        pass

    def do_GET(self):
        Source.paths.append(self.path)
        if self.path.startswith('/to/'):
            self.send_response(302); self.send_header('Location', urllib.parse.unquote(self.path[4:])); self.send_header('Content-Length', '0'); self.end_headers(); return
        if self.headers.get('X-Key') != 'secret':
            self.send_response(403); self.send_header('Content-Length', '0'); self.end_headers(); return
        start = int(self.headers['Range'].split('=')[1].split('-')[0]) if self.headers.get('Range') else 0
        part = self.body[start:]
        self.send_response(206 if start else 200)
        self.send_header('Content-Type', 'audio/flac')
        self.send_header('Content-Length', str(len(part)))
        if start:
            self.send_header('Content-Range', f'bytes {start}-{len(self.body) - 1}/{len(self.body)}')
        self.end_headers()
        self.wfile.write(part)


def mpd(representation, top='', period_base='', kind='static', periods=1, doctype=''):
    """A manifest as Tidal-family sources answer it (measured: one period, FLAC in MP4, a SegmentTemplate with a
    SegmentTimeline and $Number$, absolute https addresses), with the parts a test changes."""
    period = (f'<Period id="0">{period_base}<AdaptationSet id="0" contentType="audio" mimeType="audio/mp4" lang="und" segmentAlignment="true">'
              f'<Role schemeIdUri="urn:mpeg:dash:role:2011" value="main"/>{representation}</AdaptationSet></Period>')
    text = (f"<?xml version='1.0' encoding='UTF-8'?>{doctype}\n"
            f'<MPD xmlns="urn:mpeg:dash:schema:mpd:2011" profiles="urn:mpeg:dash:profile:isoff-main:2011" type="{kind}" '
            f'minBufferTime="PT3.993S" mediaPresentationDuration="PT4M11.573S">{top}{period * periods}</MPD>')
    return base64.b64encode(text.encode()).decode()


def flac(template, codecs='flac', bandwidth='1038258', rid='FLAC,44100,16'):
    return f'<Representation id="{rid}" codecs="{codecs}" bandwidth="{bandwidth}" audioSamplingRate="44100">{template}</Representation>'


TIDAL = ('<SegmentTemplate timescale="44100" initialization="https://cdn.example/a/0.mp4?token=t&amp;x=1" '
         'media="https://cdn.example/a/$Number$.mp4?token=t&amp;x=1" startNumber="1">'
         '<SegmentTimeline><S d="176128" r="61"/><S d="174448"/></SegmentTimeline></SegmentTemplate>')
ANY = lambda host: True


class DashPlanTest(unittest.TestCase):
    def test_the_measured_tidal_form_gives_its_segments_in_order(self):
        page, entry = dash_plan(mpd(flac(TIDAL)), ANY)
        self.assertEqual('audio/mp4; codecs="flac"', page['mime'])
        self.assertEqual(63, len(page['segments']))
        self.assertEqual(251573, page['durationMs'])
        self.assertEqual({'t': 0.0, 'd': 176128 / 44100}, page['segments'][0])
        self.assertAlmostEqual(62 * 176128 / 44100, page['segments'][-1]['t'])
        self.assertAlmostEqual(174448 / 44100, page['segments'][-1]['d'])
        self.assertEqual('https://cdn.example/a/0.mp4?token=t&x=1', entry['init'])
        self.assertEqual('https://cdn.example/a/1.mp4?token=t&x=1', entry['url'](0))
        self.assertEqual('https://cdn.example/a/63.mp4?token=t&x=1', entry['url'](62))
        self.assertNotIn('cdn.example', json.dumps(page), 'the page gets no address')

    def test_base_urls_time_marks_and_the_best_playable_representation(self):
        template = ('<SegmentTemplate timescale="1000" initialization="$RepresentationID$/init.mp4" media="$RepresentationID$/$Time%08d$.m4s">'
                    '<SegmentTimeline><S t="1000" d="4000" r="1"/><S d="2000"/></SegmentTimeline></SegmentTemplate>')
        manifest = mpd(flac('', codecs='mp4a.40.2', bandwidth='9999999', rid='aac') + flac(template, bandwidth='900', rid='low')
                       + flac(template, bandwidth='1400', rid='hi'), top='<BaseURL>https://cdn.example/root/</BaseURL>',
                       period_base='<BaseURL>p/</BaseURL>')
        page, entry = dash_plan(manifest, ANY)
        self.assertEqual('https://cdn.example/root/p/hi/init.mp4', entry['init'])
        self.assertEqual(['https://cdn.example/root/p/hi/00001000.m4s', 'https://cdn.example/root/p/hi/00005000.m4s',
                          'https://cdn.example/root/p/hi/00009000.m4s'], [entry['url'](i) for i in range(3)])
        self.assertEqual([{'t': 0.0, 'd': 4.0}, {'t': 4.0, 'd': 4.0}, {'t': 8.0, 'd': 2.0}], page['segments'])
        self.assertEqual(10000, page['durationMs'])

    def test_a_fixed_segment_duration_and_an_open_repeat_end_with_the_presentation(self):
        fixed = '<SegmentTemplate timescale="10" duration="40" initialization="https://c.example/i" media="https://c.example/$Number%03d$" startNumber="0"/>'
        page, entry = dash_plan(mpd(flac(fixed)), ANY)
        self.assertEqual(63, len(page['segments']))
        self.assertEqual('https://c.example/000', entry['url'](0))
        self.assertAlmostEqual(251.6 - 62 * 4, page['segments'][-1]['d'])
        open_repeat = TIDAL.replace('<S d="176128" r="61"/><S d="174448"/>', '<S d="176128" r="-1"/>')
        self.assertEqual(63, len(dash_plan(mpd(flac(open_repeat)), ANY)[0]['segments']))

    def test_what_is_not_played_is_refused(self):
        cases = {
            'entity': mpd(flac(TIDAL), doctype='<!DOCTYPE MPD [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'),
            'live': mpd(flac(TIDAL), kind='dynamic'),
            'periods': mpd(flac(TIDAL), periods=2),
            'aac': mpd(flac(TIDAL, codecs='mp4a.40.2')),
            'list': mpd(flac('<SegmentList><SegmentURL media="https://cdn.example/1.mp4"/></SegmentList>')),
            'mark': mpd(flac(TIDAL.replace('$Number$', '$SubNumber$'))),
            'scheme': mpd(flac(TIDAL.replace('https://cdn.example/a/$Number$', 'file:///C:/a/$Number$'))),
            'relative': mpd(flac(TIDAL.replace('https://cdn.example/a/', ''))),
            'count': mpd(flac(TIDAL.replace('r="61"', f'r="{DASH_SEGMENTS}"'))),
            'open repeat in the middle': mpd(flac(TIDAL.replace('r="61"', 'r="-1"'))),
            'no timing': mpd(flac(TIDAL.replace('<SegmentTimeline><S d="176128" r="61"/><S d="174448"/></SegmentTimeline>', ''))),
            'not xml': base64.b64encode(b'<MPD><Period>').decode(),
            'not base64 text': base64.b64encode(b'\xff\xfe<MPD/>').decode(),
            'over 1 MB': base64.b64encode(b'<MPD>' + b' ' * (1024 * 1024) + b'</MPD>').decode(),
        }
        for name, manifest in cases.items():
            with self.subTest(name), self.assertRaises(DashRefused):
                dash_plan(manifest, ANY)
        with self.assertRaises(DashRefused):
            dash_plan(mpd(flac(TIDAL)), lambda host: host != 'cdn.example')


class ExtensionHostTest(unittest.TestCase):
    def setUp(self):
        self.area = Path(tempfile.mkdtemp())
        runner = self.area / 'runner.py'
        runner.write_text(FAKE_RUNNER, encoding='utf-8')
        self.host = ExtensionHost('0.0-test', data=self.area / 'data', command=[sys.executable, str(runner)],
                                  check_host=lambda host: host in ('127.0.0.1', 'localhost'))

    def tearDown(self):
        self.host.stop()

    def test_registry_decides_without_starting_the_runner(self):
        self.assertFalse(self.host.needed())
        (self.area / 'data').mkdir()
        (self.area / 'data' / 'registry.json').write_text(json.dumps({'extensions': [
            {'id': 'lyrics', 'enabled': True, 'hooks': ['lyrics']},
            {'id': 'off', 'enabled': False, 'hooks': ['audio-source']}]}), encoding='utf-8')
        self.assertFalse(self.host.needed())
        (self.area / 'data' / 'registry.json').write_text(json.dumps({'extensions': [
            {'id': 'flac', 'enabled': True, 'hooks': ['audio-source']}]}), encoding='utf-8')
        self.assertTrue(self.host.needed())
        self.assertFalse(self.host.running())

    def test_relay_adds_the_token_and_accept_and_hides_the_source_address(self):
        status, value = self.host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'}})
        self.assertEqual(200, status)
        self.assertTrue(value['stream']['media'].startswith('/ext/media/'))
        self.assertNotIn('url', value['stream'])
        self.assertNotIn('headers', value['stream'])
        _, seen = self.host.call('GET', '/v1/health')
        self.assertEqual(ACCEPT, seen['seen'][0]['accept'])

    def test_the_data_folder_goes_in_the_environment_never_on_the_command_line(self):
        # Java reads its command line in the Windows code page: a Thai or Hangul user folder would arrive as "?".
        data = self.area / 'ทดสอบ 한글' / 'extensions'
        host = ExtensionHost('0.0-test', data=data, command=self.host.command)
        try:
            _, seen = host.call('GET', '/v1/health')
            self.assertEqual(str(data), seen['data'])
            self.assertNotIn('--data', seen['args'])
            self.assertTrue(all(a.isascii() for a in seen['args']), seen['args'])
        finally:
            host.stop()

    def test_the_sign_in_window_goes_in_the_environment_never_on_the_command_line(self):
        window = self.area / 'ทดสอบ 한글' / 'webview-auth.ps1'
        window.parent.mkdir(parents=True)
        window.write_text('# test', encoding='utf-8')
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command, auth=window)
        try:
            _, seen = host.call('GET', '/v1/health')
            self.assertEqual(str(window), seen['auth'])
            self.assertTrue(all(a.isascii() for a in seen['args']), seen['args'])
        finally:
            host.stop()

    def test_without_the_sign_in_window_the_runner_is_not_told_of_one(self):
        with mock.patch.dict(os.environ, {'HANGUL_EXT_AUTH': str(self.area / 'missing.ps1')}):
            host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command)
            try:
                self.assertIsNone(host.auth)
                self.assertIsNone(host.call('GET', '/v1/health')[1]['auth'])
            finally:
                host.stop()

    def test_the_installed_sign_in_window_is_found_beside_the_helper(self):
        with mock.patch.dict(os.environ, {'HANGUL_EXT_AUTH': ''}):
            self.assertEqual(Path(extension_host.ROOT) / 'webview-auth.ps1', extension_host.auth_window())

    def test_a_system_proxy_never_carries_the_runner_calls(self):
        with mock.patch.dict(os.environ, {'HTTP_PROXY': 'http://127.0.0.1:9', 'http_proxy': 'http://127.0.0.1:9', 'NO_PROXY': '', 'no_proxy': ''}):
            self.assertEqual(200, self.host.call('GET', '/v1/health', timeout=10)[0])

    def test_a_runner_that_ends_soon_after_ready_waits_before_the_next_start(self):
        quitter = self.area / 'quitter.py'
        quitter.write_text('print("READY 9", flush=True)', encoding='utf-8')
        now = [0.0]
        host = ExtensionHost(data=self.area / 'data', command=[sys.executable, str(quitter)], clock=lambda: now[0])
        try:
            host.ensure()
            host.process.wait(10)
            now[0] = 1.0
            with self.assertRaises(RunnerUnavailable):
                host.ensure()
            self.assertEqual(1, host.failures)
        finally:
            host.stop()

    def test_only_known_runner_paths_are_allowed(self):
        self.assertEqual('/v1/order', self.host.allowed('POST', '/v1/order'))
        self.assertEqual('/v1/session', self.host.allowed('POST', '/v1/session'))
        self.assertEqual('/v1/audio/scan', self.host.allowed('POST', '/v1/audio/scan'))
        self.assertEqual('/v1/audio/scan/abc_123-XYZ', self.host.allowed('GET', '/v1/audio/scan/abc_123-XYZ'))
        self.assertEqual('/v1/audio/scan/abc_123-XYZ/cancel', self.host.allowed('POST', '/v1/audio/scan/abc_123-XYZ/cancel'))
        self.assertEqual('/v1/extensions/app.x/enabled', self.host.allowed('POST', '/v1/extensions/app.x/enabled'))
        self.assertEqual('/v1/attempts/latest?track=abc', self.host.allowed('GET', '/v1/attempts/latest?track=abc'))
        for method, path in (
            ('POST', '/v1/shutdown'), ('POST', '/v1/extensions/../x/remove'), ('POST', '/v1/extensions/a/b/remove'),
            ('POST', '/v1/order?x=1'), ('POST', '/v1/extensions/../enabled'), ('POST', '/v1/extensions/App.X/enabled'),
            ('POST', '/v1/extensions/nodot/enabled'), ('GET', '/v1/audio/scan'), ('POST', '/v1/audio/scan/abc'),
            ('GET', '/v1/audio/scan/abc/cancel'), ('GET', '/v1/audio/scan/bad.id'), ('GET', '/v1/audio/scan/' + 'a' * 65),
            ('GET', '/v1/audio/scan/abc?x=1'), ('POST', '/v1/audio/scan/abc/cancel?x=1'), ('POST', '/v1/audio/scan/../health/cancel'),
        ):
            self.assertIsNone(self.host.allowed(method, path), (method, path))

    def test_scan_routes_wrap_media_tokens_strip_secrets_and_forward_legacy_404_and_attempt_id(self):
        status, started = self.host.relay('POST', '/v1/audio/scan', {'track': {'id': 't1'}})
        self.assertEqual((200, 'scan-plain', 'running'), (status, started['scanId'], started['status']))
        seen = self.host.call('GET', '/v1/health')[1]['seen'][-1]
        self.assertEqual(ACCEPT, seen['accept'], 'scan start attaches ACCEPT codecs/manifest')

        status, polled = self.host.relay('GET', '/v1/audio/scan/scan-plain')
        self.assertEqual((200, True), (status, polled['found']))
        self.assertTrue(polled['audio']['stream']['media'].startswith('/ext/media/'))
        self.assertNotIn('url', polled['audio']['stream'])
        self.assertNotIn('headers', polled['audio']['stream'])
        self.assertNotIn('secret', json.dumps(polled))
        self.assertNotIn('127.0.0.1:1', json.dumps(polled))

        # Refused DASH manifest inside scan response marks found=False, notes attemptId, updates attempt and clears chosen.
        refused = mpd(flac(TIDAL), kind='dynamic')
        status, bad_dash = self.host.relay('POST', '/v1/audio/scan', {'track': {'id': 'track0000000000000000z', 'manifest': refused}})
        self.assertEqual((200, False, None, 'not-playable'), (status, bad_dash['found'], bad_dash['audio'], bad_dash['reason']))
        self.assertEqual(False, bad_dash['items'][0]['chosen'])
        self.assertEqual(False, bad_dash['attempt']['open']['ok'])
        self.assertEqual('Spotify', bad_dash['attempt']['fallback'])
        self.assertTrue(bad_dash['attempt'].get('notedByRunner'))
        note = self.host.call('GET', '/v1/health')[1]['seen'][-1]
        self.assertEqual(('track0000000000000000z', 9), (note['trackId'], note['attemptId']))

        # When /v1/attempts/note fails, _note_refused still returns a locally synthesized open.ok=False/fallback attempt.
        status, local_dash = self.host.relay('POST', '/v1/audio/scan', {'track': {'id': 'fail-note', 'manifest': refused}})
        self.assertEqual((200, False, None, 'not-playable'), (status, local_dash['found'], local_dash['audio'], local_dash['reason']))
        self.assertEqual(False, local_dash['items'][0]['chosen'])
        self.assertEqual(False, local_dash['attempt']['open']['ok'])
        self.assertEqual('Spotify', local_dash['attempt']['fallback'])
        self.assertTrue(local_dash['attempt']['open']['error'].startswith('DASH manifest not played: not a static MPD'))

        # Cancel and legacy 404 passthrough.
        status, canceled = self.host.relay('POST', '/v1/audio/scan/scan-plain/cancel', {})
        self.assertEqual((200, 'canceled'), (status, canceled['status']))
        status, legacy = self.host.relay('POST', '/v1/audio/scan', {'track': {'id': 't1', 'legacy': True}})
        self.assertEqual((404, 'not-found'), (status, legacy['error']))

        # /v1/attempts/note passes attemptId through untouched.
        status, noted = self.host.relay('POST', '/v1/attempts/note', {'trackId': 't1', 'attemptId': 42, 'fallback': 'Spotify'})
        self.assertEqual((200, 42), (status, noted['body']['attemptId']))

    def test_the_store_paths_pass_only_their_own_queries(self):
        self.assertEqual('/v1/store', self.host.allowed('GET', '/v1/store'))
        self.assertEqual('/v1/store?force=1', self.host.allowed('GET', '/v1/store?force=1'))
        self.assertEqual('/v1/store/downloads?repo=alice/good', self.host.allowed('GET', '/v1/store/downloads?repo=alice/good'))
        self.assertEqual('/v1/store/downloads?repo=alice%2Fgood', self.host.allowed('GET', '/v1/store/downloads?repo=alice%2Fgood'))
        self.assertEqual('/v1/store/repos', self.host.allowed('POST', '/v1/store/repos'))
        self.assertEqual('/v1/store/install', self.host.allowed('POST', '/v1/store/install'))
        for method, path in (('GET', '/v1/store?force=1&x=2'), ('GET', '/v1/store?force=0'), ('GET', '/v1/store/downloads?repo=a/b&x=1'),
                             ('GET', '/v1/store/downloads?repo=https://evil.example/a'), ('GET', '/v1/store/downloads?other=a/b'),
                             ('GET', '/v1/store/downloads?repo=a/b/c'), ('POST', '/v1/store?force=1'), ('POST', '/v1/store/install?x=1'),
                             ('GET', '/v1/store/repos'), ('GET', '/v1/store/install'), ('POST', '/v1/store/other')):
            self.assertIsNone(self.host.allowed(method, path), (method, path))
        _, value = self.host.call('GET', '/v1/store?force=1')
        self.assertEqual('/v1/store?force=1', value['path'], 'the store query reaches the runner as it is')

    def test_media_relay_sends_the_source_headers_and_range(self):
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Source)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            media = self.host.register({'url': f'http://127.0.0.1:{server.server_port}/a.flac', 'headers': {'X-Key': 'secret', 'Host': 'evil'}})
            with self.host.open_media(media, 'bytes=100-') as response:
                self.assertEqual(206, response.status)
                self.assertEqual(Source.body[100:], response.read())
            refused = self.host.register({'url': f'http://127.0.0.1:{server.server_port}/a.flac', 'headers': {}})
            with self.host.open_media(refused) as response:
                self.assertEqual(403, response.code)
            with self.assertRaises(LookupError):
                self.host.open_media('unknown')
            # The first address of a plain stream is held to the same host rule as a redirect (the test host allows
            # only 127.0.0.1 and localhost), and a refused one is not requested at all.
            for address in (f'http://10.0.0.1:{server.server_port}/a.flac', 'http:///a.flac'):
                with self.subTest(address), self.assertRaisesRegex(LookupError, 'media-refused'):
                    self.host.open_media(self.host.register({'url': address, 'headers': {}}))
            Source.paths.clear()
            loopback = self.host.register({'url': f'http://127.0.0.1:{server.server_port}/a.flac', 'headers': {'X-Key': 'secret'}})
            with mock.patch.object(self.host, 'check_host', lambda host: False), self.assertRaisesRegex(LookupError, 'media-refused'):
                self.host.open_media(loopback)
            self.assertEqual([], Source.paths)
            here = f'http://127.0.0.1:{server.server_port}'
            moved = lambda to: self.host.register({'url': here + '/to/' + urllib.parse.quote(to, safe=''), 'headers': {'X-Key': 'secret'}})
            # The same host keeps the extension's headers; another host does not get them.
            with self.host.open_media(moved(here + '/a.flac')) as response:
                self.assertEqual(200, response.status)
            with self.host.open_media(moved(f'http://localhost:{server.server_port}/a.flac')) as response:
                self.assertEqual(403, response.code)
            # An address on this computer or network is never followed (the test host allows only 127.0.0.1).
            with self.host.open_media(moved(f'http://10.0.0.1:{server.server_port}/a.flac')) as response:
                self.assertEqual(302, response.code)
        finally:
            server.shutdown()
            server.server_close()

    def test_a_dash_answer_gives_the_page_its_plan_and_one_address_whose_parts_are_relayed(self):
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Source)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            here = f'http://127.0.0.1:{server.server_port}'
            template = TIDAL.replace('https://cdn.example', here)
            status, value = self.host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'manifest': mpd(flac(template))}})
            self.assertEqual(200, status)
            stream = value['stream']
            self.assertEqual({'codec', 'quality', 'expiresAt', 'dash', 'media'}, set(stream))
            self.assertEqual(63, len(stream['dash']['segments']))
            self.assertNotIn(here, json.dumps(value), 'no source address, header or manifest reaches the page')
            media = stream['media'][len('/ext/media/'):]
            Source.paths.clear()
            with self.host.open_media(media, part='init') as response:
                self.assertEqual(200, response.status)
            with self.host.open_media(media, 'bytes=100-', part=62) as response:
                self.assertEqual(206, response.status)
                self.assertEqual(Source.body[100:], response.read())
            self.assertEqual(['/a/0.mp4?token=t&x=1', '/a/63.mp4?token=t&x=1'], Source.paths, 'with the source headers (else 403) and the range')
            for part in (None, 63, -1, 'other'):
                with self.subTest(part), self.assertRaises(LookupError):
                    self.host.open_media(media, part=part)
            plain = self.host.relay('POST', '/v1/audio', {'track': {'id': 'b', 'url': here + '/a.flac'}})[1]['stream']['media']
            with self.assertRaises(LookupError):
                self.host.open_media(plain[len('/ext/media/'):], part='init')
        finally:
            server.shutdown()
            server.server_close()

    def test_a_dash_answer_the_helper_does_not_play_is_no_answer_and_says_why(self):
        refused = mpd(flac(TIDAL), kind='dynamic')
        status, value = self.host.relay('POST', '/v1/audio', {'track': {'id': 'track0000000000000000a', 'manifest': refused}})
        self.assertEqual((200, False, 'not-playable', None), (status, value['found'], value['reason'], value['stream']))
        self.assertEqual(False, value['attempt']['open']['ok'])
        self.assertEqual('Spotify', value['attempt']['fallback'])
        self.assertTrue(value['attempt']['open']['error'].startswith('DASH manifest not played: not a static MPD'))
        note = self.host.call('GET', '/v1/health')[1]['seen'][-1]
        self.assertEqual('track0000000000000000a', note['trackId'])
        self.assertEqual('Spotify', note['fallback'])
        self.assertTrue(note['open']['error'].startswith('DASH manifest not played: not a static MPD'), note)

    def test_the_runner_calls_never_ask_to_close_the_connection(self):
        # AdGuard's local filtering resets or stalls answers to `Connection: close` (2026-11-03).
        self.assertIsNone(self.host.call('GET', '/v1/extensions')[1]['connection'])
        self.assertIsNone(self.host.call('POST', '/v1/session', {'source': None})[1]['connection'])

    def test_a_runner_that_does_not_answer_is_not_told_as_a_failed_start(self):
        with self.assertRaises(RunnerUnavailable) as raised:
            self.host.call('GET', '/v1/hang', timeout=1)
        self.assertEqual('runner-no-answer', str(raised.exception))
        self.assertEqual(0, self.host.failures)
        self.assertTrue(self.host.running())
        self.assertEqual(200, self.host.call('GET', '/v1/health')[0])

    def test_a_runner_that_never_gets_ready_backs_off(self):
        broken = self.area / 'broken.py'
        broken.write_text('print("nope", flush=True)', encoding='utf-8')
        now = [0.0]
        host = ExtensionHost(data=self.area / 'data', command=[sys.executable, str(broken)], clock=lambda: now[0], start_timeout=5)
        with self.assertRaises(RunnerUnavailable):
            host.ensure()
        # Within the wait it is not started again.
        with self.assertRaises(RunnerUnavailable):
            host.ensure()
        self.assertEqual(1, host.failures)
        now[0] = 6.0
        with self.assertRaises(RunnerUnavailable):
            host.ensure()
        self.assertEqual(2, host.failures)

    def test_a_runner_log_that_is_not_utf8_never_blocks_it(self):
        # Java writes its log in the Windows code page; an unread pipe would fill and stop every request.
        noisy = self.area / 'noisy.py'
        noisy.write_text(textwrap.dedent('''
            import http.server, sys
            class H(http.server.BaseHTTPRequestHandler):
                def log_message(self, *a): pass
                def do_GET(self):
                    sys.stdout.buffer.write(b'ext: nessun abbinamento \\x96 caff\\xe8\\n' * 4000); sys.stdout.buffer.flush()
                    self.send_response(200); self.send_header('Content-Length', '2'); self.end_headers(); self.wfile.write(b'{}')
            server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
            print('READY', server.server_port, flush=True)
            server.serve_forever()
        '''), encoding='utf-8')
        host = ExtensionHost(data=self.area / 'data', command=[sys.executable, str(noisy)])
        try:
            for _ in range(3):
                self.assertEqual(200, host.call('GET', '/v1/health', timeout=10)[0])
        finally:
            host.stop()

    def test_missing_runtime_is_reported_not_started(self):
        host = ExtensionHost(data=self.area / 'data', command=None)
        with self.assertRaises(RunnerUnavailable) as raised:
            host.ensure()
        self.assertEqual('runner-missing', str(raised.exception))

    def test_accept_enables_transform_and_dynamically_gates_aac_by_capabilities_and_wmf(self):
        # Default/headless (no capabilities): transform=True, no aac, no manifestCodecs.
        self.host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'}})
        seen0 = self.host.call('GET', '/v1/health')[1]['seen'][-1]
        self.assertEqual(True, seen0['accept']['transform'])
        self.assertEqual(True, seen0['accept']['manifest'])
        self.assertNotIn('aac', seen0['accept']['codecs'])
        self.assertNotIn('manifestCodecs', seen0['accept'])
        self.assertNotIn('capabilities', seen0)

        # Windows with WMF AAC MFT + CEF WAV support and mseAac=False (Spotify 1.3.9.2055):
        # codecs includes aac for progressive playback, while manifestCodecs omits aac so the runner skips DASH AAC.
        wmf_host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command, wmf_probe=lambda: True)
        try:
            for route in ('/v1/audio', '/v1/audio/pick', '/v1/audio/again', '/v1/audio/scan'):
                wmf_host.relay('POST', route, {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'},
                                               'capabilities': {'nativeAac': False, 'wav': True, 'mseAac': False}})
                sent = wmf_host.call('GET', '/v1/health')[1]['seen'][-1]
                self.assertEqual(True, sent['accept']['transform'], route)
                self.assertIn('aac', sent['accept']['codecs'], route)
                self.assertEqual(list(extension_host.BASE_CODECS), sent['accept'].get('manifestCodecs'), route)
                self.assertNotIn('aac', sent['accept']['manifestCodecs'], route)
                self.assertNotIn('capabilities', sent, route)
            # When MSE AAC is supported, manifestCodecs is omitted (or allows aac) so DASH AAC is permitted.
            wmf_host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'},
                                                 'capabilities': {'nativeAac': False, 'wav': True, 'mseAac': True}})
            sent_mse = wmf_host.call('GET', '/v1/health')[1]['seen'][-1]
            self.assertIn('aac', sent_mse['accept']['codecs'])
            self.assertNotIn('manifestCodecs', sent_mse['accept'])
        finally:
            wmf_host.stop()

        # Windows N/KN (no AAC MFT): even with CEF WAV support, aac is excluded without error.
        n_host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command, wmf_probe=lambda: False)
        try:
            n_host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'},
                                               'capabilities': {'nativeAac': False, 'wav': True, 'mseAac': False}})
            sent_n = n_host.call('GET', '/v1/health')[1]['seen'][-1]
            self.assertNotIn('aac', sent_n['accept']['codecs'])
            self.assertNotIn('manifestCodecs', sent_n['accept'])
            # Native CEF AAC with MSE AAC includes aac and omits manifestCodecs.
            n_host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'},
                                               'capabilities': {'nativeAac': True, 'wav': False, 'mseAac': True}})
            sent_native = n_host.call('GET', '/v1/health')[1]['seen'][-1]
            self.assertIn('aac', sent_native['accept']['codecs'])
            self.assertNotIn('manifestCodecs', sent_native['accept'])
            # Native CEF AAC without MSE AAC still omits aac from manifestCodecs.
            n_host.relay('POST', '/v1/audio', {'track': {'id': 'a', 'url': 'https://cdn.example/a.flac'},
                                               'capabilities': {'nativeAac': True, 'wav': False, 'mseAac': False}})
            sent_no_mse = n_host.call('GET', '/v1/health')[1]['seen'][-1]
            self.assertIn('aac', sent_no_mse['accept']['codecs'])
            self.assertEqual(list(extension_host.BASE_CODECS), sent_no_mse['accept'].get('manifestCodecs'))
        finally:
            n_host.stop()

    def test_transformed_stream_relays_via_runner_media_token_and_hides_secrets(self):
        status, value = self.host.relay('POST', '/v1/audio', {'track': {'id': 'enc-1', 'transformed': True, 'mediaToken': 'tok-flac-1'}})
        self.assertEqual(200, status)
        stream = value['stream']
        self.assertTrue(stream['transformed'])
        self.assertTrue(stream['media'].startswith('/ext/media/'))
        for secret_key in ('url', 'headers', 'manifest', 'mediaToken', 'keyHex', 'ivHex', 'transform'):
            self.assertNotIn(secret_key, stream)
        dumped = json.dumps(value)
        for leak in ('tok-flac-1', 'secret.cdn', 'Bearer leak', '00112233445566778899aabbccddeeff', '0001020304050607', 'blowfish-cbc-pattern'):
            self.assertNotIn(leak, dumped)

        media_id = stream['media'][len('/ext/media/'):]
        expected = b'fLaC' + bytes(range(256)) * 2
        with self.host.open_media(media_id) as resp:
            self.assertEqual((200, 'audio/flac', 'no-store', 'bytes'),
                             (resp.status, resp.headers.get('Content-Type'), resp.headers.get('Cache-Control'), resp.headers.get('Accept-Ranges')))
            self.assertEqual(expected, resp.read())
        with self.host.open_media(media_id, 'bytes=0-0') as resp:
            self.assertEqual((206, f'bytes 0-0/{len(expected)}'), (resp.status, resp.headers.get('Content-Range')))
            self.assertEqual(expected[:1], resp.read())
        with self.host.open_media(media_id, 'bytes=10-29') as resp:
            self.assertEqual(206, resp.status)
            self.assertEqual(expected[10:30], resp.read())
        with self.host.open_media(media_id, 'bytes=-16') as resp:
            self.assertEqual(206, resp.status)
            self.assertEqual(expected[-16:], resp.read())
        with self.host.open_media(media_id, f'bytes={len(expected) + 10}-') as resp:
            self.assertEqual((416, f'bytes */{len(expected)}'), (resp.status, resp.headers.get('Content-Range')))
        with self.host.open_media(media_id, method='HEAD') as resp:
            self.assertEqual((200, str(len(expected))), (resp.status, resp.headers.get('Content-Length')))
            self.assertEqual(b'', resp.read())

        calls = self.host.call('GET', '/v1/health')[1]['mediaCalls']
        self.assertTrue(calls and all(c['connection'] is None for c in calls), 'runner media calls never send Connection: close')

        # Upstream error status propagation (401/403/404/410/502).
        for code in (401, 403, 404, 410, 502):
            err_res = self.host.relay('POST', '/v1/audio', {'track': {'id': f'e-{code}', 'transformed': True, 'mediaToken': f'tok-{code}'}})[1]
            err_id = err_res['stream']['media'][len('/ext/media/'):]
            with self.subTest(code), self.host.open_media(err_id) as resp:
                self.assertEqual(code, resp.status)

        # Invalid mediaToken and manifest+transform are refused.
        bad_tok = self.host.relay('POST', '/v1/audio', {'track': {'id': 'bad-t', 'transformed': True, 'mediaToken': '../escape'}})[1]
        self.assertEqual((False, 'not-playable', None), (bad_tok['found'], bad_tok['reason'], bad_tok['stream']))
        bad_combo = self.host.relay('POST', '/v1/audio', {'track': {'id': 'bad-m', 'transformed': True, 'mediaToken': 'tok-flac-1', 'manifest': mpd(flac(TIDAL))}})[1]
        self.assertEqual((False, 'not-playable', None), (bad_combo['found'], bad_combo['reason'], bad_combo['stream']))

    def test_progressive_aac_transcodes_to_wav_with_range_head_416_and_error_passthrough(self):
        fake_wav = b'RIFF' + (36 + 200).to_bytes(4, 'little') + b'WAVEfmt ' + b'\x00' * 28 + bytes(range(200))
        decode_calls = []

        def fake_decode(raw, content_type=''):
            decode_calls.append((raw, content_type))
            return fake_wav

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Source)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command,
                             check_host=lambda h: h == '127.0.0.1', wmf_probe=lambda: True, aac_decoder=fake_decode)
        try:
            caps = {'nativeAac': False, 'wav': True, 'mseAac': False}
            # 1) Plain URL progressive AAC -> transcoded once, cached across 200/206/416/HEAD.
            res = host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-url', 'url': f'http://127.0.0.1:{server.server_port}/a.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4'},
                'capabilities': caps,
            })[1]
            mid = res['stream']['media'][len('/ext/media/'):]
            with host.open_media(mid) as r:
                self.assertEqual((200, 'audio/wav', 'bytes', 'no-store', str(len(fake_wav))),
                                 (r.status, r.headers.get('Content-Type'), r.headers.get('Accept-Ranges'), r.headers.get('Cache-Control'), r.headers.get('Content-Length')))
                self.assertEqual(fake_wav, r.read())
            for hdr, exp_range, exp_slice in (
                ('bytes=0-0', f'bytes 0-0/{len(fake_wav)}', fake_wav[:1]),
                ('bytes=44-103', f'bytes 44-103/{len(fake_wav)}', fake_wav[44:104]),
                ('bytes=200-', f'bytes 200-{len(fake_wav) - 1}/{len(fake_wav)}', fake_wav[200:]),
                ('bytes=-32', f'bytes {len(fake_wav) - 32}-{len(fake_wav) - 1}/{len(fake_wav)}', fake_wav[-32:]),
            ):
                with self.subTest(hdr), host.open_media(mid, hdr) as r:
                    self.assertEqual((206, 'audio/wav', exp_range, str(len(exp_slice))),
                                     (r.status, r.headers.get('Content-Type'), r.headers.get('Content-Range'), r.headers.get('Content-Length')))
                    self.assertEqual(exp_slice, r.read())
            with host.open_media(mid, 'bytes=999999-') as r:
                self.assertEqual((416, f'bytes */{len(fake_wav)}', '0'), (r.status, r.headers.get('Content-Range'), r.headers.get('Content-Length')))
            # Multi-range and non-byte Range units are ignored per RFC 9110 -> 200 full WAV response.
            for ignored_range in ('bytes=0-1,2-3', 'items=0-5', 'bytes='):
                with self.subTest(ignored_range=ignored_range), host.open_media(mid, ignored_range) as r:
                    self.assertEqual((200, 'audio/wav', str(len(fake_wav)), None),
                                     (r.status, r.headers.get('Content-Type'), r.headers.get('Content-Length'), r.headers.get('Content-Range')))
                    self.assertEqual(fake_wav, r.read())
            with host.open_media(mid, method='HEAD') as r:
                self.assertEqual((200, 'audio/wav', str(len(fake_wav))), (r.status, r.headers.get('Content-Type'), r.headers.get('Content-Length')))
                self.assertEqual(b'', r.read())
            self.assertEqual(1, len(decode_calls), 'WAV cache serves repeated Range/HEAD without re-decoding')

            # 2) Transformed (Blowfish) + AAC stream combines runner relay + WMF WAV decode.
            tr_res = host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-enc', 'transformed': True, 'mediaToken': 'tok-aac-1', 'codec': 'aac', 'mimeType': 'audio/mp4'},
                'capabilities': caps,
            })[1]
            tr_id = tr_res['stream']['media'][len('/ext/media/'):]
            with host.open_media(tr_id, 'bytes=0-11') as r:
                self.assertEqual((206, 'audio/wav'), (r.status, r.headers.get('Content-Type')))
                self.assertEqual(fake_wav[:12], r.read())
            self.assertEqual((b'FAKE-M4A-DECRYPTED-PAYLOAD', 'audio/mp4'), decode_calls[-1])

            # 3) Upstream 403/410 on transformed AAC propagates exact status without calling decoder.
            before = len(decode_calls)
            err_tr = host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-410', 'transformed': True, 'mediaToken': 'tok-410', 'codec': 'aac', 'mimeType': 'audio/mp4'},
                'capabilities': caps,
            })[1]
            with host.open_media(err_tr['stream']['media'][len('/ext/media/'):]) as r:
                self.assertEqual(410, r.status)
            self.assertEqual(before, len(decode_calls))

            # 4) Native CEF AAC skips WMF decoding and streams raw upstream bytes directly.
            nat_res = host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-nat', 'transformed': True, 'mediaToken': 'tok-aac-1', 'codec': 'aac', 'mimeType': 'audio/mp4'},
                'capabilities': {'nativeAac': True, 'wav': True, 'mseAac': True},
            })[1]
            with host.open_media(nat_res['stream']['media'][len('/ext/media/'):]) as r:
                self.assertEqual((200, 'audio/mp4', b'FAKE-M4A-DECRYPTED-PAYLOAD'), (r.status, r.headers.get('Content-Type'), r.read()))
            self.assertEqual(before, len(decode_calls))

            # 5) fMP4 DASH AAC manifest is still refused even when accept.codecs includes aac.
            aac_dash = host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-dash', 'manifest': mpd(flac(TIDAL, codecs='mp4a.40.2'))},
                'capabilities': caps,
            })[1]
            self.assertEqual((False, 'not-playable', None), (aac_dash['found'], aac_dash['reason'], aac_dash['stream']))
        finally:
            host.stop()
            server.shutdown()
            server.server_close()

        # 6) Windows N/KN (wmf_probe=False) refuses an unexpected AAC progressive stream cleanly.
        n_host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command, wmf_probe=lambda: False)
        try:
            refused = n_host.relay('POST', '/v1/audio', {
                'track': {'id': 'aac-kn', 'url': 'https://cdn.example/a.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4'},
                'capabilities': {'nativeAac': False, 'wav': True, 'mseAac': False},
            })[1]
            self.assertEqual((False, 'not-playable', None), (refused['found'], refused['reason'], refused['stream']))
        finally:
            n_host.stop()

    def test_wav_cache_lru_evicts_oldest_and_keeps_recently_hit_track(self):
        wavs = {f'/t{i}.m4a': b'RIFF' + bytes([i]) * 60 for i in (1, 2, 3)}
        decode_count = []

        def fake_decode(raw, content_type=''):
            idx = raw[0]
            decode_count.append(idx)
            return b'RIFF' + bytes([idx]) * 60

        class TaggedSource(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                idx = int(self.path.strip('/').split('.')[0][1:])
                body = bytes([idx]) * 32
                self.send_response(200)
                self.send_header('Content-Type', 'audio/mp4')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), TaggedSource)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command,
                             check_host=lambda h: h == '127.0.0.1', wmf_probe=lambda: True, aac_decoder=fake_decode)
        try:
            here = f'http://127.0.0.1:{server.server_port}'
            m1 = host.register({'url': f'{here}/t1.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            m2 = host.register({'url': f'{here}/t2.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            m3 = host.register({'url': f'{here}/t3.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})

            with host.open_media(m1) as r:
                self.assertEqual(wavs['/t1.m4a'], r.read())
            with host.open_media(m2) as r:
                self.assertEqual(wavs['/t2.m4a'], r.read())
            self.assertEqual([1, 2], decode_count)
            self.assertEqual([m1, m2], list(host._wav_cache))

            # Re-request m1 (cache hit) -> promotes m1 to most recently used; m2 becomes LRU.
            with host.open_media(m1, 'bytes=0-15') as r:
                self.assertEqual((206, wavs['/t1.m4a'][:16]), (r.status, r.read()))
            self.assertEqual([1, 2], decode_count)
            self.assertEqual([m2, m1], list(host._wav_cache))

            # Request m3 -> exceeds WAV_CACHE_KEEP=2, evicts m2 while keeping m1 and m3.
            with host.open_media(m3) as r:
                self.assertEqual(wavs['/t3.m4a'], r.read())
            self.assertEqual([1, 2, 3], decode_count)
            self.assertEqual([m1, m3], list(host._wav_cache))
            self.assertEqual(len(wavs['/t1.m4a']) + len(wavs['/t3.m4a']), host._wav_cache_bytes)

            # m1 is still cached (no re-decode); m2 was evicted (triggers re-decode).
            with host.open_media(m1) as r:
                self.assertEqual(wavs['/t1.m4a'], r.read())
            self.assertEqual([1, 2, 3], decode_count)
            with host.open_media(m2) as r:
                self.assertEqual(wavs['/t2.m4a'], r.read())
            self.assertEqual([1, 2, 3, 2], decode_count)
            self.assertEqual([m1, m2], list(host._wav_cache))
        finally:
            host.stop()
            server.shutdown()
            server.server_close()

    def test_wav_cache_max_bytes_eviction_and_oversized_track_bypass(self):
        sizes = {1: 60, 2: 60, 3: 120}
        decode_count = []

        def fake_decode(raw, content_type=''):
            idx = raw[0]
            decode_count.append(idx)
            return b'RIFF' + bytes([idx]) * (sizes[idx] - 4)

        class SizedSource(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_): pass
            def do_GET(self):
                idx = int(self.path.strip('/').split('.')[0][1:])
                body = bytes([idx]) * 16
                self.send_response(200)
                self.send_header('Content-Type', 'audio/mp4')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), SizedSource)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command,
                             check_host=lambda h: h == '127.0.0.1', wmf_probe=lambda: True, aac_decoder=fake_decode)
        try:
            here = f'http://127.0.0.1:{server.server_port}'
            m1 = host.register({'url': f'{here}/t1.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            m2 = host.register({'url': f'{here}/t2.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            m3 = host.register({'url': f'{here}/t3.m4a', 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            with mock.patch.object(extension_host, 'WAV_CACHE_MAX_BYTES', 100):
                # 1) m1 (60 B <= 100 B) is cached.
                with host.open_media(m1) as r:
                    self.assertEqual((200, 60), (r.status, len(r.read())))
                self.assertEqual([m1], list(host._wav_cache))
                self.assertEqual(60, host._wav_cache_bytes)

                # 2) m2 (60 B): combined 120 B > 100 B -> evicts m1, keeps only m2.
                with host.open_media(m2) as r:
                    self.assertEqual((200, 60), (r.status, len(r.read())))
                self.assertEqual([m2], list(host._wav_cache))
                self.assertEqual(60, host._wav_cache_bytes)

                # 3) m3 (120 B > 100 B cap): served cleanly (200 & 206) without caching or evicting m2.
                with host.open_media(m3) as r:
                    self.assertEqual((200, 120), (r.status, len(r.read())))
                self.assertEqual([m2], list(host._wav_cache))
                self.assertEqual(60, host._wav_cache_bytes)
                with host.open_media(m3, 'bytes=0-19') as r:
                    self.assertEqual((206, 20), (r.status, len(r.read())))
                self.assertEqual([1, 2, 3, 3], decode_count, 'oversized track bypasses cache and decodes on demand')
                self.assertEqual([m2], list(host._wav_cache))
        finally:
            host.stop()
            server.shutdown()
            server.server_close()

    def test_wav_cache_concurrent_requests_decode_once(self):
        fake_wav = b'RIFF' + bytes(range(200))
        decode_lock = threading.Lock()
        decode_calls = []

        def slow_decode(raw, content_type=''):
            import time
            time.sleep(0.05)
            with decode_lock:
                decode_calls.append(raw)
            return fake_wav

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Source)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command,
                             check_host=lambda h: h == '127.0.0.1', wmf_probe=lambda: True, aac_decoder=slow_decode)
        try:
            here = f'http://127.0.0.1:{server.server_port}'
            mid = host.register({'url': f'{here}/a.m4a', 'headers': {'X-Key': 'secret'},
                                 'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            workers = 6
            barrier = threading.Barrier(workers)
            results = [None] * workers
            errors = []

            def worker(idx):
                try:
                    barrier.wait(timeout=5)
                    if idx % 3 == 0:
                        with host.open_media(mid) as r:
                            results[idx] = (r.status, r.read())
                    elif idx % 3 == 1:
                        with host.open_media(mid, 'bytes=0-15') as r:
                            results[idx] = (r.status, r.read())
                    else:
                        with host.open_media(mid, method='HEAD') as r:
                            results[idx] = (r.status, r.headers.get('Content-Length'), r.read())
                except Exception as exc:
                    errors.append(exc)

            threads = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
            for th in threads:
                th.start()
            for th in threads:
                th.join(timeout=10)

            self.assertEqual([], errors)
            self.assertEqual(1, len(decode_calls), 'decode_lock must serialize concurrent requests to a single decode')
            for idx in range(workers):
                if idx % 3 == 0:
                    self.assertEqual((200, fake_wav), results[idx])
                elif idx % 3 == 1:
                    self.assertEqual((206, fake_wav[:16]), results[idx])
                else:
                    self.assertEqual((200, str(len(fake_wav)), b''), results[idx])
        finally:
            host.stop()
            server.shutdown()
            server.server_close()

    def test_wav_cache_cleared_on_stop(self):
        fake_wav = b'RIFF' + b'\x01' * 80
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Source)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        host = ExtensionHost('0.0-test', data=self.area / 'data', command=self.host.command,
                             check_host=lambda h: h == '127.0.0.1', wmf_probe=lambda: True,
                             aac_decoder=lambda raw, content_type='': fake_wav)
        try:
            here = f'http://127.0.0.1:{server.server_port}'
            m1 = host.register({'url': f'{here}/a.m4a', 'headers': {'X-Key': 'secret'},
                                'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            m2 = host.register({'url': f'{here}/b.m4a', 'headers': {'X-Key': 'secret'},
                                'codec': 'aac', 'mimeType': 'audio/mp4', 'transcode_aac': True})
            with host.open_media(m1) as r:
                self.assertEqual(200, r.status)
            with host.open_media(m2) as r:
                self.assertEqual(200, r.status)
            self.assertEqual(2, len(host._wav_cache))
            self.assertEqual(len(fake_wav) * 2, host._wav_cache_bytes)

            host.stop()
            self.assertEqual({}, host._wav_cache)
            self.assertEqual(0, host._wav_cache_bytes)
        finally:
            host.stop()
            server.shutdown()
            server.server_close()

    def test_parse_byte_range_ignores_multi_range_and_non_byte_units(self):
        self.assertEqual(('full', 0, 99), extension_host._parse_byte_range(None, 100))
        self.assertEqual(('full', 0, 99), extension_host._parse_byte_range('bytes=0-1,2-3', 100))
        self.assertEqual(('full', 0, 99), extension_host._parse_byte_range('items=0-5', 100))
        self.assertEqual(('full', 0, 99), extension_host._parse_byte_range('bytes=', 100))
        self.assertEqual(('partial', 0, 0), extension_host._parse_byte_range('bytes=0-0', 100))
        self.assertEqual(('partial', 90, 99), extension_host._parse_byte_range('bytes=-10', 100))
        self.assertEqual(('unsatisfiable', None, None), extension_host._parse_byte_range('bytes=100-', 100))
        self.assertEqual(('unsatisfiable', None, None), extension_host._parse_byte_range('bytes=-0', 100))
        self.assertEqual(('unsatisfiable', None, None), extension_host._parse_byte_range('bytes=20-10', 100))


if __name__ == '__main__':
    unittest.main()
