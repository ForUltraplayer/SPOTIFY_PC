# @file wmf_aac.py
# @brief Probe Windows Media Foundation AAC decoding availability and decode progressive AAC/M4A streams to 16-bit PCM WAV via ctypes.
import ctypes
import struct
import sys
import uuid

MAX_INPUT_BYTES = 128 * 1024 * 1024
MAX_PCM_BYTES = 256 * 1024 * 1024
MAX_EMPTY_SAMPLES = 256

_COINIT_MULTITHREADED = 0x0
_S_OK = 0
_S_FALSE = 1
_RPC_E_CHANGED_MODE = -2147417850  # 0x80010106
_MF_VERSION = 0x00020070
_MFSTARTUP_LITE = 1

_MFT_ENUM_FLAG_SYNCMFT = 0x00000001
_MFT_ENUM_FLAG_ASYNCMFT = 0x00000002
_MFT_ENUM_FLAG_LOCALMFT = 0x00000010
_MFT_ENUM_FLAG_SORTANDFILTER = 0x00000040
_MFT_DECODER_FLAGS = (
    _MFT_ENUM_FLAG_SYNCMFT
    | _MFT_ENUM_FLAG_ASYNCMFT
    | _MFT_ENUM_FLAG_LOCALMFT
    | _MFT_ENUM_FLAG_SORTANDFILTER
)

_MF_SOURCE_READER_ALL_STREAMS = 0xFFFFFFFE
_MF_SOURCE_READER_FIRST_AUDIO_STREAM = 0xFFFFFFFD
_MF_SOURCE_READERF_ERROR = 0x00000001
_MF_SOURCE_READERF_ENDOFSTREAM = 0x00000002
_MF_SOURCE_READERF_CURRENTMEDIATYPECHANGED = 0x00000020


class WmfAacError(RuntimeError):
    """Raised when Windows Media Foundation cannot decode an AAC/M4A input."""


if sys.platform == 'win32':
    from ctypes import wintypes

    class _GUID(ctypes.Structure):
        _fields_ = [
            ('Data1', wintypes.DWORD),
            ('Data2', wintypes.WORD),
            ('Data3', wintypes.WORD),
            ('Data4', ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_str(cls, text):
            return cls.from_buffer_copy(uuid.UUID(text).bytes_le)

    class _MFT_REGISTER_TYPE_INFO(ctypes.Structure):
        _fields_ = [('guidMajorType', _GUID), ('guidSubtype', _GUID)]

    _MFT_CATEGORY_AUDIO_DECODER = _GUID.from_str('9ea73fb4-ef7a-4559-8d5d-719d8f0426c7')
    _MFMediaType_Audio = _GUID.from_str('73647561-0000-0010-8000-00aa00389b71')
    _MFAudioFormat_PCM = _GUID.from_str('00000001-0000-0010-8000-00aa00389b71')
    _MFAudioFormat_AAC = _GUID.from_str('00001610-0000-0010-8000-00aa00389b71')
    _MF_MT_MAJOR_TYPE = _GUID.from_str('48eba18e-f8c9-4687-bf11-0a74c9f96a8f')
    _MF_MT_SUBTYPE = _GUID.from_str('f7e34c9a-42e8-4714-b74b-cb29d72c35e5')
    _MF_MT_AUDIO_NUM_CHANNELS = _GUID.from_str('37e48bf5-645e-4c5b-89de-ada9e29b696a')
    _MF_MT_AUDIO_SAMPLES_PER_SECOND = _GUID.from_str('5faeeae7-0290-4c31-9e8a-c534f68d9dba')
    _MF_MT_AUDIO_BITS_PER_SAMPLE = _GUID.from_str('f2deb57f-40fa-4764-aa33-ed4f2d1ff669')
    _IID_IMFAttributes = _GUID.from_str('2cd2d921-c447-44a7-a13c-4adabfc247e3')
    _MF_BYTESTREAM_ORIGIN_NAME = _GUID.from_str('fc358288-3cb6-460c-a424-b6681260375a')
    _MF_BYTESTREAM_CONTENT_TYPE = _GUID.from_str('fc358289-3cb6-460c-a424-b6681260375a')


def _hr_hex(hr):
    return f'0x{hr & 0xFFFFFFFF:08x}'


def _load_wmf_dlls():
    if sys.platform != 'win32':
        raise WmfAacError('Windows Media Foundation is only available on Windows')
    try:
        ole32 = ctypes.WinDLL('ole32')
        mfplat = ctypes.WinDLL('mfplat')
        mfreadwrite = ctypes.WinDLL('mfreadwrite')
        shlwapi = ctypes.WinDLL('shlwapi')
    except OSError as error:
        raise WmfAacError(f'failed to load Windows Media Foundation DLL: {error}') from error

    try:
        ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        ole32.CoInitializeEx.restype = ctypes.c_long
        ole32.CoUninitialize.argtypes = []
        ole32.CoUninitialize.restype = None
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None

        mfplat.MFStartup.argtypes = [wintypes.ULONG, wintypes.DWORD]
        mfplat.MFStartup.restype = ctypes.c_long
        mfplat.MFShutdown.argtypes = []
        mfplat.MFShutdown.restype = ctypes.c_long
        mfplat.MFTEnumEx.argtypes = [
            _GUID,
            wintypes.UINT,
            ctypes.POINTER(_MFT_REGISTER_TYPE_INFO),
            ctypes.POINTER(_MFT_REGISTER_TYPE_INFO),
            ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)),
            ctypes.POINTER(wintypes.UINT),
        ]
        mfplat.MFTEnumEx.restype = ctypes.c_long
        mfplat.MFCreateMediaType.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
        mfplat.MFCreateMediaType.restype = ctypes.c_long
        mfplat.MFCreateMFByteStreamOnStream.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        mfplat.MFCreateMFByteStreamOnStream.restype = ctypes.c_long

        mfreadwrite.MFCreateSourceReaderFromByteStream.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        mfreadwrite.MFCreateSourceReaderFromByteStream.restype = ctypes.c_long

        shlwapi.SHCreateMemStream.argtypes = [ctypes.c_char_p, wintypes.UINT]
        shlwapi.SHCreateMemStream.restype = ctypes.c_void_p
    except AttributeError as error:
        raise WmfAacError(f'missing Windows Media Foundation entry point: {error}') from error

    return ole32, mfplat, mfreadwrite, shlwapi


def _com_method(ptr, index, restype, *argtypes):
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtable[index])


def _com_release(ptr):
    if ptr:
        raw = ptr.value if isinstance(ptr, ctypes.c_void_p) else ptr
        if raw:
            _com_method(raw, 2, wintypes.ULONG)(raw)


class _ComMfScope:
    """Thread-local COM + Media Foundation lifetime guard (paired CoInitializeEx/MFStartup)."""

    def __init__(self, ole32, mfplat):
        self.ole32 = ole32
        self.mfplat = mfplat
        self._co_owned = False
        self._mf_started = False

    def __enter__(self):
        hr_co = self.ole32.CoInitializeEx(None, _COINIT_MULTITHREADED)
        if hr_co in (_S_OK, _S_FALSE):
            self._co_owned = True
        elif hr_co != _RPC_E_CHANGED_MODE:
            raise WmfAacError(f'CoInitializeEx failed: {_hr_hex(hr_co)}')
        hr_mf = self.mfplat.MFStartup(_MF_VERSION, _MFSTARTUP_LITE)
        if hr_mf < 0:
            if self._co_owned:
                self.ole32.CoUninitialize()
                self._co_owned = False
            raise WmfAacError(f'MFStartup failed: {_hr_hex(hr_mf)}')
        self._mf_started = True
        return self

    def __exit__(self, *_):
        if self._mf_started:
            self.mfplat.MFShutdown()
            self._mf_started = False
        if self._co_owned:
            self.ole32.CoUninitialize()
            self._co_owned = False


def _sniff_origin(data, content_type=''):
    """Select container filename and MIME hint for MFCreateSourceReaderFromByteStream."""
    head = bytes(data[:16])
    if len(head) >= 12 and head[4:8] == b'ftyp':
        return 'stream.m4a', 'audio/mp4'
    if (len(head) >= 7 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0) or head[:3] == b'ID3':
        return 'stream.aac', 'audio/aac'
    mime = (content_type or '').split(';')[0].strip().lower()
    if mime in ('audio/aac', 'audio/x-aac', 'audio/aacp'):
        return 'stream.aac', 'audio/aac'
    return 'stream.m4a', 'audio/mp4'


def build_wav_header(pcm_size, sample_rate, channels, bits_per_sample=16):
    """Build a standard 44-byte RIFF/WAVE 16-bit PCM header."""
    if bits_per_sample != 16:
        raise WmfAacError(f'unsupported PCM bit depth: {bits_per_sample}')
    if not (1 <= channels <= 8):
        raise WmfAacError(f'unsupported channel count: {channels}')
    if not (8000 <= sample_rate <= 384000):
        raise WmfAacError(f'unsupported sample rate: {sample_rate}')
    if pcm_size < 0 or pcm_size + 36 > 0xFFFFFFFF:
        raise WmfAacError(f'invalid PCM payload size: {pcm_size}')
    block_align = channels * (bits_per_sample // 8)
    byte_rate = sample_rate * block_align
    return struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF',
        36 + pcm_size,
        b'WAVE',
        b'fmt ',
        16,
        1,
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        b'data',
        pcm_size,
    )


def probe_wmf_aac():
    """Return True when Windows Media Foundation and at least one AAC audio decoder MFT are available."""
    if sys.platform != 'win32':
        return False
    try:
        ole32, mfplat, _mfreadwrite, _shlwapi = _load_wmf_dlls()
        with _ComMfScope(ole32, mfplat):
            in_type = _MFT_REGISTER_TYPE_INFO(_MFMediaType_Audio, _MFAudioFormat_AAC)
            pp_activate = ctypes.POINTER(ctypes.c_void_p)()
            count = wintypes.UINT(0)
            hr = mfplat.MFTEnumEx(
                _MFT_CATEGORY_AUDIO_DECODER,
                _MFT_DECODER_FLAGS,
                ctypes.byref(in_type),
                None,
                ctypes.byref(pp_activate),
                ctypes.byref(count),
            )
            if hr < 0:
                return False
            found = int(count.value)
            if pp_activate:
                try:
                    for index in range(found):
                        _com_release(pp_activate[index])
                finally:
                    ole32.CoTaskMemFree(pp_activate)
            return found > 0
    except (WmfAacError, OSError, ValueError):
        return False


def _read_pcm_format(reader):
    cur_mt = ctypes.c_void_p()
    hr = _com_method(reader, 6, ctypes.c_long, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p))(
        reader, _MF_SOURCE_READER_FIRST_AUDIO_STREAM, ctypes.byref(cur_mt)
    )
    if hr < 0 or not cur_mt.value:
        raise WmfAacError(f'GetCurrentMediaType failed: {_hr_hex(hr)}')
    try:
        get_uint32 = _com_method(cur_mt.value, 7, ctypes.c_long, ctypes.POINTER(_GUID), ctypes.POINTER(wintypes.UINT))
        channels = wintypes.UINT(0)
        sample_rate = wintypes.UINT(0)
        bits_per_sample = wintypes.UINT(0)
        hr_ch = get_uint32(cur_mt.value, ctypes.byref(_MF_MT_AUDIO_NUM_CHANNELS), ctypes.byref(channels))
        hr_sr = get_uint32(cur_mt.value, ctypes.byref(_MF_MT_AUDIO_SAMPLES_PER_SECOND), ctypes.byref(sample_rate))
        hr_bps = get_uint32(cur_mt.value, ctypes.byref(_MF_MT_AUDIO_BITS_PER_SAMPLE), ctypes.byref(bits_per_sample))
        if hr_ch < 0 or hr_sr < 0 or hr_bps < 0:
            raise WmfAacError(
                f'PCM format attributes unavailable: ch={_hr_hex(hr_ch)} sr={_hr_hex(hr_sr)} bps={_hr_hex(hr_bps)}'
            )
        return int(sample_rate.value), int(channels.value), int(bits_per_sample.value)
    finally:
        _com_release(cur_mt)


def decode_aac_to_pcm(data, content_type='', max_pcm_bytes=MAX_PCM_BYTES):
    """Decode progressive M4A/AAC bytes to (pcm_bytes, sample_rate, channels, bits_per_sample) via WMF IMFSourceReader."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise WmfAacError('AAC input must be bytes-like')
    raw = bytes(data)
    if not raw:
        raise WmfAacError('AAC input is empty')
    if len(raw) > MAX_INPUT_BYTES:
        raise WmfAacError(f'AAC input exceeds {MAX_INPUT_BYTES} bytes')
    if max_pcm_bytes <= 0 or max_pcm_bytes > MAX_PCM_BYTES:
        raise WmfAacError(f'invalid max_pcm_bytes: {max_pcm_bytes}')

    ole32, mfplat, mfreadwrite, shlwapi = _load_wmf_dlls()
    origin_name, mime_hint = _sniff_origin(raw, content_type)

    with _ComMfScope(ole32, mfplat):
        istream = None
        bstream = ctypes.c_void_p()
        reader = ctypes.c_void_p()
        try:
            istream = shlwapi.SHCreateMemStream(raw, len(raw))
            if not istream:
                raise WmfAacError('SHCreateMemStream returned NULL')
            hr = mfplat.MFCreateMFByteStreamOnStream(istream, ctypes.byref(bstream))
            if hr < 0 or not bstream.value:
                raise WmfAacError(f'MFCreateMFByteStreamOnStream failed: {_hr_hex(hr)}')

            attrs = ctypes.c_void_p()
            hr_qi = _com_method(
                bstream.value, 0, ctypes.c_long, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)
            )(bstream.value, ctypes.byref(_IID_IMFAttributes), ctypes.byref(attrs))
            if hr_qi >= 0 and attrs.value:
                try:
                    set_str = _com_method(attrs.value, 25, ctypes.c_long, ctypes.POINTER(_GUID), wintypes.LPCWSTR)
                    set_str(attrs.value, ctypes.byref(_MF_BYTESTREAM_ORIGIN_NAME), origin_name)
                    set_str(attrs.value, ctypes.byref(_MF_BYTESTREAM_CONTENT_TYPE), mime_hint)
                finally:
                    _com_release(attrs)

            hr = mfreadwrite.MFCreateSourceReaderFromByteStream(bstream.value, None, ctypes.byref(reader))
            if hr < 0 or not reader.value:
                raise WmfAacError(f'MFCreateSourceReaderFromByteStream failed: {_hr_hex(hr)}')

            set_selection = _com_method(reader.value, 4, ctypes.c_long, wintypes.DWORD, wintypes.BOOL)
            hr = set_selection(reader.value, _MF_SOURCE_READER_ALL_STREAMS, False)
            if hr < 0:
                raise WmfAacError(f'SetStreamSelection(ALL, False) failed: {_hr_hex(hr)}')
            hr = set_selection(reader.value, _MF_SOURCE_READER_FIRST_AUDIO_STREAM, True)
            if hr < 0:
                raise WmfAacError(f'SetStreamSelection(FIRST_AUDIO, True) failed: {_hr_hex(hr)}')

            req_mt = ctypes.c_void_p()
            hr = mfplat.MFCreateMediaType(ctypes.byref(req_mt))
            if hr < 0 or not req_mt.value:
                raise WmfAacError(f'MFCreateMediaType failed: {_hr_hex(hr)}')
            try:
                set_guid = _com_method(req_mt.value, 24, ctypes.c_long, ctypes.POINTER(_GUID), ctypes.POINTER(_GUID))
                set_uint32 = _com_method(req_mt.value, 21, ctypes.c_long, ctypes.POINTER(_GUID), wintypes.UINT)
                hr = set_guid(req_mt.value, ctypes.byref(_MF_MT_MAJOR_TYPE), ctypes.byref(_MFMediaType_Audio))
                if hr >= 0:
                    hr = set_guid(req_mt.value, ctypes.byref(_MF_MT_SUBTYPE), ctypes.byref(_MFAudioFormat_PCM))
                if hr >= 0:
                    hr = set_uint32(req_mt.value, ctypes.byref(_MF_MT_AUDIO_BITS_PER_SAMPLE), 16)
                if hr < 0:
                    raise WmfAacError(f'configuring target PCM media type failed: {_hr_hex(hr)}')
                hr = _com_method(
                    reader.value, 7, ctypes.c_long, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p
                )(reader.value, _MF_SOURCE_READER_FIRST_AUDIO_STREAM, None, req_mt.value)
                if hr < 0:
                    raise WmfAacError(f'SetCurrentMediaType(PCM16) failed: {_hr_hex(hr)}')
            finally:
                _com_release(req_mt)

            sample_rate, channels, bits_per_sample = _read_pcm_format(reader.value)
            read_sample = _com_method(
                reader.value,
                9,
                ctypes.c_long,
                wintypes.DWORD,
                wintypes.DWORD,
                ctypes.POINTER(wintypes.DWORD),
                ctypes.POINTER(wintypes.DWORD),
                ctypes.POINTER(ctypes.c_longlong),
                ctypes.POINTER(ctypes.c_void_p),
            )

            pcm = bytearray()
            empty_samples = 0
            while True:
                actual_stream = wintypes.DWORD(0)
                stream_flags = wintypes.DWORD(0)
                timestamp = ctypes.c_longlong(0)
                sample = ctypes.c_void_p()
                hr = read_sample(
                    reader.value,
                    _MF_SOURCE_READER_FIRST_AUDIO_STREAM,
                    0,
                    ctypes.byref(actual_stream),
                    ctypes.byref(stream_flags),
                    ctypes.byref(timestamp),
                    ctypes.byref(sample),
                )
                if hr < 0:
                    _com_release(sample)
                    raise WmfAacError(f'ReadSample failed: {_hr_hex(hr)}')
                try:
                    if stream_flags.value & _MF_SOURCE_READERF_ERROR:
                        raise WmfAacError('IMFSourceReader reported stream error')
                    if stream_flags.value & _MF_SOURCE_READERF_CURRENTMEDIATYPECHANGED:
                        new_sr, new_ch, new_bps = _read_pcm_format(reader.value)
                        if pcm and (new_sr, new_ch, new_bps) != (sample_rate, channels, bits_per_sample):
                            raise WmfAacError('PCM format changed mid-stream')
                        sample_rate, channels, bits_per_sample = new_sr, new_ch, new_bps
                    if sample.value:
                        empty_samples = 0
                        cbuf = ctypes.c_void_p()
                        hr = _com_method(sample.value, 41, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))(
                            sample.value, ctypes.byref(cbuf)
                        )
                        if hr < 0 or not cbuf.value:
                            raise WmfAacError(f'ConvertToContiguousBuffer failed: {_hr_hex(hr)}')
                        try:
                            data_ptr = ctypes.c_void_p()
                            cur_len = wintypes.DWORD(0)
                            hr = _com_method(
                                cbuf.value,
                                3,
                                ctypes.c_long,
                                ctypes.POINTER(ctypes.c_void_p),
                                ctypes.c_void_p,
                                ctypes.POINTER(wintypes.DWORD),
                            )(cbuf.value, ctypes.byref(data_ptr), None, ctypes.byref(cur_len))
                            if hr < 0:
                                raise WmfAacError(f'IMFMediaBuffer.Lock failed: {_hr_hex(hr)}')
                            try:
                                chunk_len = int(cur_len.value)
                                if chunk_len:
                                    if not data_ptr.value:
                                        raise WmfAacError('IMFMediaBuffer.Lock returned NULL data pointer')
                                    if len(pcm) + chunk_len > max_pcm_bytes:
                                        raise WmfAacError(f'decoded PCM exceeds {max_pcm_bytes} bytes')
                                    pcm.extend(ctypes.string_at(data_ptr.value, chunk_len))
                            finally:
                                _com_method(cbuf.value, 4, ctypes.c_long)(cbuf.value)
                        finally:
                            _com_release(cbuf)
                    elif not (stream_flags.value & _MF_SOURCE_READERF_ENDOFSTREAM):
                        empty_samples += 1
                        if empty_samples > MAX_EMPTY_SAMPLES:
                            raise WmfAacError(f'ReadSample exceeded {MAX_EMPTY_SAMPLES} consecutive empty samples')
                finally:
                    _com_release(sample)

                if stream_flags.value & _MF_SOURCE_READERF_ENDOFSTREAM:
                    break

            if not pcm:
                raise WmfAacError('decoded PCM output is empty')
            if bits_per_sample != 16:
                raise WmfAacError(f'expected 16-bit PCM output, got {bits_per_sample}-bit')
            return bytes(pcm), sample_rate, channels, bits_per_sample
        finally:
            _com_release(reader)
            _com_release(bstream)
            _com_release(istream)


def decode_aac_to_wav(data, content_type='', max_pcm_bytes=MAX_PCM_BYTES):
    """Decode progressive M4A/AAC bytes into a complete 16-bit PCM RIFF/WAVE payload."""
    pcm, sample_rate, channels, bits_per_sample = decode_aac_to_pcm(
        data, content_type=content_type, max_pcm_bytes=max_pcm_bytes
    )
    return build_wav_header(len(pcm), sample_rate, channels, bits_per_sample) + pcm
