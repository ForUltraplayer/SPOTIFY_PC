# @file test_wmf_aac.py
# @brief Verify Windows Media Foundation AAC probing, WAV header generation, N/KN fallback, and real M4A/ADTS decoding.
import ctypes
import math
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock
import uuid
import wmf_aac


def _encode_pcm_to_m4a_via_wmf(sample_rate=44100, channels=2, duration_sec=0.25, freq_hz=440.0):
    """Synthesize a real valid M4A (AAC-LC in MP4) fixture using Windows Media Foundation IMFSinkWriter."""
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [
            ('Data1', wintypes.DWORD),
            ('Data2', wintypes.WORD),
            ('Data3', wintypes.WORD),
            ('Data4', ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_str(cls, text):
            return cls.from_buffer_copy(uuid.UUID(text).bytes_le)

    def com_call(ptr, idx, restype, *argtypes):
        raw = ptr.value if isinstance(ptr, ctypes.c_void_p) else ptr
        vt = ctypes.cast(raw, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vt[idx])
        return lambda *args: fn(raw, *args)

    def release(ptr):
        raw = ptr.value if isinstance(ptr, ctypes.c_void_p) else ptr
        if raw:
            com_call(raw, 2, wintypes.ULONG)()

    ole32 = ctypes.WinDLL('ole32')
    mfplat = ctypes.WinDLL('mfplat')
    mfreadwrite = ctypes.WinDLL('mfreadwrite')
    mfplat.MFCreateMediaType.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    mfplat.MFCreateMediaType.restype = ctypes.c_long
    mfplat.MFCreateSample.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    mfplat.MFCreateSample.restype = ctypes.c_long
    mfplat.MFCreateMemoryBuffer.argtypes = [wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
    mfplat.MFCreateMemoryBuffer.restype = ctypes.c_long
    mfreadwrite.MFCreateSinkWriterFromURL.argtypes = [
        wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
    ]
    mfreadwrite.MFCreateSinkWriterFromURL.restype = ctypes.c_long

    MF_MT_MAJOR_TYPE = GUID.from_str('48eba18e-f8c9-4687-bf11-0a74c9f96a8f')
    MF_MT_SUBTYPE = GUID.from_str('f7e34c9a-42e8-4714-b74b-cb29d72c35e5')
    MF_MT_AUDIO_NUM_CHANNELS = GUID.from_str('37e48bf5-645e-4c5b-89de-ada9e29b696a')
    MF_MT_AUDIO_SAMPLES_PER_SECOND = GUID.from_str('5faeeae7-0290-4c31-9e8a-c534f68d9dba')
    MF_MT_AUDIO_BITS_PER_SAMPLE = GUID.from_str('f2deb57f-40fa-4764-aa33-ed4f2d1ff669')
    MF_MT_AUDIO_AVG_BYTES_PER_SECOND = GUID.from_str('1aab75c8-cfef-451c-ab95-ac034b8e1731')
    MF_MT_AUDIO_BLOCK_ALIGNMENT = GUID.from_str('322de230-9eeb-43bd-ab7a-ff412251541d')
    MFMediaType_Audio = GUID.from_str('73647561-0000-0010-8000-00aa00389b71')
    MFAudioFormat_PCM = GUID.from_str('00000001-0000-0010-8000-00aa00389b71')
    MFAudioFormat_AAC = GUID.from_str('00001610-0000-0010-8000-00aa00389b71')

    tmp = tempfile.NamedTemporaryFile(suffix='.m4a', delete=False)
    tmp_path = tmp.name
    tmp.close()

    hr_co = ole32.CoInitializeEx(None, 0)
    co_owned = hr_co in (0, 1)
    hr_mf = mfplat.MFStartup(0x00020070, 1)
    assert hr_mf >= 0, f'MFStartup failed: {hr_mf:#x}'
    sw = out_mt = in_mt = buf = samp = None
    try:
        sw = ctypes.c_void_p()
        hr = mfreadwrite.MFCreateSinkWriterFromURL(tmp_path, None, None, ctypes.byref(sw))
        assert hr == 0, f'MFCreateSinkWriterFromURL failed: {hr & 0xFFFFFFFF:#x}'

        out_mt = ctypes.c_void_p()
        mfplat.MFCreateMediaType(ctypes.byref(out_mt))
        com_call(out_mt, 24, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(GUID))(
            ctypes.byref(MF_MT_MAJOR_TYPE), ctypes.byref(MFMediaType_Audio)
        )
        com_call(out_mt, 24, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(GUID))(
            ctypes.byref(MF_MT_SUBTYPE), ctypes.byref(MFAudioFormat_AAC)
        )
        com_call(out_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(ctypes.byref(MF_MT_AUDIO_BITS_PER_SAMPLE), 16)
        com_call(out_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_SAMPLES_PER_SECOND), sample_rate
        )
        com_call(out_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_NUM_CHANNELS), channels
        )
        com_call(out_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_AVG_BYTES_PER_SECOND), 16000
        )

        stream_idx = wintypes.DWORD(0)
        hr = com_call(sw, 3, ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD))(
            out_mt, ctypes.byref(stream_idx)
        )
        assert hr == 0, f'AddStream failed: {hr & 0xFFFFFFFF:#x}'

        in_mt = ctypes.c_void_p()
        mfplat.MFCreateMediaType(ctypes.byref(in_mt))
        com_call(in_mt, 24, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(GUID))(
            ctypes.byref(MF_MT_MAJOR_TYPE), ctypes.byref(MFMediaType_Audio)
        )
        com_call(in_mt, 24, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(GUID))(
            ctypes.byref(MF_MT_SUBTYPE), ctypes.byref(MFAudioFormat_PCM)
        )
        block_align = channels * 2
        com_call(in_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(ctypes.byref(MF_MT_AUDIO_BITS_PER_SAMPLE), 16)
        com_call(in_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_SAMPLES_PER_SECOND), sample_rate
        )
        com_call(in_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_NUM_CHANNELS), channels
        )
        com_call(in_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_BLOCK_ALIGNMENT), block_align
        )
        com_call(in_mt, 21, ctypes.c_long, ctypes.POINTER(GUID), wintypes.UINT)(
            ctypes.byref(MF_MT_AUDIO_AVG_BYTES_PER_SECOND), sample_rate * block_align
        )

        hr = com_call(sw, 4, ctypes.c_long, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p)(
            stream_idx.value, in_mt, None
        )
        assert hr == 0, f'SetInputMediaType failed: {hr & 0xFFFFFFFF:#x}'
        hr = com_call(sw, 5, ctypes.c_long)()
        assert hr == 0, f'BeginWriting failed: {hr & 0xFFFFFFFF:#x}'

        frames = int(sample_rate * duration_sec)
        pcm = bytearray()
        for i in range(frames):
            val = int(16000 * math.sin(2.0 * math.pi * freq_hz * i / sample_rate))
            pcm.extend(struct.pack('<' + 'h' * channels, *([val] * channels)))

        buf = ctypes.c_void_p()
        mfplat.MFCreateMemoryBuffer(len(pcm), ctypes.byref(buf))
        p_data = ctypes.c_void_p()
        com_call(buf, 3, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p, ctypes.c_void_p)(
            ctypes.byref(p_data), None, None
        )
        ctypes.memmove(p_data, bytes(pcm), len(pcm))
        com_call(buf, 4, ctypes.c_long)()
        com_call(buf, 6, ctypes.c_long, wintypes.DWORD)(len(pcm))

        samp = ctypes.c_void_p()
        mfplat.MFCreateSample(ctypes.byref(samp))
        com_call(samp, 42, ctypes.c_long, ctypes.c_void_p)(buf)
        com_call(samp, 36, ctypes.c_long, ctypes.c_longlong)(0)
        com_call(samp, 38, ctypes.c_long, ctypes.c_longlong)(int(duration_sec * 10_000_000))
        hr = com_call(sw, 6, ctypes.c_long, wintypes.DWORD, ctypes.c_void_p)(stream_idx.value, samp)
        assert hr == 0, f'WriteSample failed: {hr & 0xFFFFFFFF:#x}'
        hr = com_call(sw, 11, ctypes.c_long)()
        assert hr == 0, f'Finalize failed: {hr & 0xFFFFFFFF:#x}'
    finally:
        release(samp)
        release(buf)
        release(in_mt)
        release(out_mt)
        release(sw)
        mfplat.MFShutdown()
        if co_owned:
            ole32.CoUninitialize()
    try:
        with open(tmp_path, 'rb') as fp:
            return fp.read()
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _extract_adts_from_m4a(m4a_bytes, sample_rate=44100, channels=2):
    """Extract raw AAC access units from a simple single-track M4A (stsz + mdat) and wrap them with 7-byte ADTS headers."""
    sr_table = [96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350]
    sf_idx = sr_table.index(sample_rate)

    def find_boxes(buf, start, end):
        pos = start
        out = []
        while pos + 8 <= end:
            size, btype = struct.unpack('>I4s', buf[pos:pos + 8])
            header = 8
            if size == 1:
                size = struct.unpack('>Q', buf[pos + 8:pos + 16])[0]
                header = 16
            elif size == 0:
                size = end - pos
            if size < header or pos + size > end:
                break
            out.append((btype, pos + header, pos + size))
            pos += size
        return out

    stsz_sizes = []
    chunk_offset = None

    def walk(start, end):
        nonlocal chunk_offset
        for btype, body_start, body_end in find_boxes(m4a_bytes, start, end):
            if btype in (b'moov', b'trak', b'mdia', b'minf', b'stbl'):
                walk(body_start, body_end)
            elif btype == b'stsz':
                sample_size, count = struct.unpack('>II', m4a_bytes[body_start + 4:body_start + 12])
                if sample_size:
                    stsz_sizes.extend([sample_size] * count)
                else:
                    stsz_sizes.extend(struct.unpack(f'>{count}I', m4a_bytes[body_start + 12:body_start + 12 + count * 4]))
            elif btype == b'stco':
                count = struct.unpack('>I', m4a_bytes[body_start + 4:body_start + 8])[0]
                if count:
                    chunk_offset = struct.unpack('>I', m4a_bytes[body_start + 8:body_start + 12])[0]
            elif btype == b'co64':
                count = struct.unpack('>I', m4a_bytes[body_start + 4:body_start + 8])[0]
                if count:
                    chunk_offset = struct.unpack('>Q', m4a_bytes[body_start + 8:body_start + 16])[0]

    walk(0, len(m4a_bytes))
    assert stsz_sizes and chunk_offset is not None, 'failed to locate stsz/stco in M4A fixture'
    adts = bytearray()
    pos = chunk_offset
    for size in stsz_sizes:
        frame = m4a_bytes[pos:pos + size]
        pos += size
        frame_len = size + 7
        profile = 1  # AAC-LC (object_type 2 - 1)
        hdr = bytearray(7)
        hdr[0] = 0xFF
        hdr[1] = 0xF1
        hdr[2] = ((profile & 0x3) << 6) | ((sf_idx & 0xF) << 2) | ((channels >> 2) & 0x1)
        hdr[3] = ((channels & 0x3) << 6) | ((frame_len >> 11) & 0x3)
        hdr[4] = (frame_len >> 3) & 0xFF
        hdr[5] = ((frame_len & 0x7) << 5) | 0x1F
        hdr[6] = 0xFC
        adts.extend(hdr)
        adts.extend(frame)
    return bytes(adts)


class WmfAacUnitTest(unittest.TestCase):
    def test_wav_header_fields_and_validation(self):
        hdr = wmf_aac.build_wav_header(44100 * 4, 44100, 2, 16)
        self.assertEqual(44, len(hdr))
        riff, riff_size, wave, fmt, fmt_size, audio_fmt, ch, sr, byte_rate, block_align, bps, data_tag, data_size = struct.unpack(
            '<4sI4s4sIHHIIHH4sI', hdr
        )
        self.assertEqual((b'RIFF', b'WAVE', b'fmt ', b'data'), (riff, wave, fmt, data_tag))
        self.assertEqual((16, 1, 2, 44100, 176400, 4, 16), (fmt_size, audio_fmt, ch, sr, byte_rate, block_align, bps))
        self.assertEqual(44100 * 4, data_size)
        self.assertEqual(36 + data_size, riff_size)
        for bad in ((100, 44100, 2, 24), (100, 44100, 0, 16), (100, 4000, 2, 16), (-1, 44100, 2, 16)):
            with self.subTest(bad), self.assertRaises(wmf_aac.WmfAacError):
                wmf_aac.build_wav_header(*bad)

    def test_sniff_origin_detects_m4a_adts_and_mime_hint(self):
        self.assertEqual(('stream.m4a', 'audio/mp4'), wmf_aac._sniff_origin(b'\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00'))
        self.assertEqual(('stream.aac', 'audio/aac'), wmf_aac._sniff_origin(b'\xff\xf1\x50\x80\x02\x1f\xfc'))
        self.assertEqual(('stream.aac', 'audio/aac'), wmf_aac._sniff_origin(b'ID3\x03\x00\x00\x00\x00\x00\x00'))
        self.assertEqual(('stream.aac', 'audio/aac'), wmf_aac._sniff_origin(b'\x00' * 16, 'audio/aac'))
        self.assertEqual(('stream.m4a', 'audio/mp4'), wmf_aac._sniff_origin(b'\x00' * 16, 'application/octet-stream'))

    def test_probe_returns_false_cleanly_when_wmf_or_mft_missing(self):
        with mock.patch.object(wmf_aac, '_load_wmf_dlls', side_effect=wmf_aac.WmfAacError('mfplat.dll missing')):
            self.assertFalse(wmf_aac.probe_wmf_aac())
        with mock.patch.object(sys, 'platform', 'linux'):
            self.assertFalse(wmf_aac.probe_wmf_aac())

    def test_decode_rejects_empty_and_oversized_inputs(self):
        with self.assertRaises(wmf_aac.WmfAacError):
            wmf_aac.decode_aac_to_wav(b'')
        with self.assertRaises(wmf_aac.WmfAacError):
            wmf_aac.decode_aac_to_wav('not-bytes')
        with self.assertRaises(wmf_aac.WmfAacError):
            wmf_aac.decode_aac_to_wav(b'x', max_pcm_bytes=0)

    def _run_mocked_decode(self, read_sample_fn, com_dispatch=None):
        """Drive decode_aac_to_pcm with mocked COM/WMF handles so ReadSample edge cases are tested deterministically."""
        ole32 = mock.MagicMock()
        ole32.CoInitializeEx.return_value = 0
        mfplat = mock.MagicMock()
        mfplat.MFStartup.return_value = 0
        mfplat.MFShutdown.return_value = 0

        def set_out_ptr(val):
            def _fn(*args):
                out_ptr = args[-1]
                ctypes.cast(out_ptr, ctypes.POINTER(ctypes.c_void_p)).contents.value = val
                return 0
            return _fn

        mfplat.MFCreateMFByteStreamOnStream.side_effect = set_out_ptr(0x200)
        mfplat.MFCreateMediaType.side_effect = set_out_ptr(0x400)
        mfreadwrite = mock.MagicMock()
        mfreadwrite.MFCreateSourceReaderFromByteStream.side_effect = set_out_ptr(0x300)
        shlwapi = mock.MagicMock()
        shlwapi.SHCreateMemStream.return_value = 0x100

        def fake_com_method(ptr, index, restype, *argtypes):
            if ptr == 0x200 and index == 0:
                return lambda *args: -1  # skip optional IMFAttributes QI
            if ptr == 0x300 and index == 9:
                return read_sample_fn
            if com_dispatch is not None:
                res = com_dispatch(ptr, index)
                if res is not None:
                    return res
            return lambda *args: 0

        released = []
        with mock.patch.object(wmf_aac, '_load_wmf_dlls', return_value=(ole32, mfplat, mfreadwrite, shlwapi)), \
             mock.patch.object(wmf_aac, '_com_method', side_effect=fake_com_method), \
             mock.patch.object(wmf_aac, '_com_release', side_effect=lambda p: released.append(p.value if isinstance(p, ctypes.c_void_p) else p)), \
             mock.patch.object(wmf_aac, '_read_pcm_format', return_value=(44100, 2, 16)):
            return wmf_aac.decode_aac_to_pcm(b'\x00\x00\x00\x18ftypmp42', content_type='audio/mp4'), released

    def test_decode_aborts_after_consecutive_empty_samples_cap(self):
        calls = 0

        def empty_read_sample(reader, stream_idx, control_flags, p_actual, p_flags, p_ts, p_sample):
            nonlocal calls
            calls += 1
            ctypes.cast(p_flags, ctypes.POINTER(ctypes.c_uint32)).contents.value = 0
            ctypes.cast(p_sample, ctypes.POINTER(ctypes.c_void_p)).contents.value = None
            return 0

        with self.assertRaisesRegex(wmf_aac.WmfAacError, 'consecutive empty samples'):
            self._run_mocked_decode(empty_read_sample)
        self.assertEqual(wmf_aac.MAX_EMPTY_SAMPLES + 1, calls)

    def test_decode_guards_null_data_pointer_and_unlocks_buffer(self):
        unlocked = []

        def one_sample(reader, stream_idx, control_flags, p_actual, p_flags, p_ts, p_sample):
            ctypes.cast(p_flags, ctypes.POINTER(ctypes.c_uint32)).contents.value = 0
            ctypes.cast(p_sample, ctypes.POINTER(ctypes.c_void_p)).contents.value = 0x500
            return 0

        def dispatch(ptr, index):
            if ptr == 0x500 and index == 41:
                def convert(_self, p_cbuf):
                    ctypes.cast(p_cbuf, ctypes.POINTER(ctypes.c_void_p)).contents.value = 0x600
                    return 0
                return convert
            if ptr == 0x600 and index == 3:
                def lock_null(_self, p_data, _p_max, p_cur):
                    ctypes.cast(p_data, ctypes.POINTER(ctypes.c_void_p)).contents.value = None
                    ctypes.cast(p_cur, ctypes.POINTER(ctypes.c_uint32)).contents.value = 16
                    return 0
                return lock_null
            if ptr == 0x600 and index == 4:
                def unlock(_self):
                    unlocked.append(_self)
                    return 0
                return unlock
            return None

        with mock.patch.object(ctypes, 'string_at', side_effect=AssertionError('string_at must not be called on NULL pointer')):
            with self.assertRaisesRegex(wmf_aac.WmfAacError, 'NULL data pointer'):
                self._run_mocked_decode(one_sample, com_dispatch=dispatch)
        self.assertEqual([0x600], unlocked, 'IMFMediaBuffer.Unlock must still run in finally')


@unittest.skipUnless(sys.platform == 'win32' and wmf_aac.probe_wmf_aac(), 'Windows Media Foundation AAC MFT unavailable')
class WmfAacRealDecodeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m4a = _encode_pcm_to_m4a_via_wmf(sample_rate=44100, channels=2, duration_sec=0.25, freq_hz=440.0)
        cls.adts = _extract_adts_from_m4a(cls.m4a, sample_rate=44100, channels=2)

    def _assert_valid_wav(self, wav, expected_sr=44100, expected_ch=2):
        self.assertGreater(len(wav), 44)
        riff, riff_size, wave, fmt, fmt_size, audio_fmt, ch, sr, byte_rate, block_align, bps, data_tag, data_size = struct.unpack(
            '<4sI4s4sIHHIIHH4sI', wav[:44]
        )
        self.assertEqual((b'RIFF', b'WAVE', b'fmt ', b'data'), (riff, wave, fmt, data_tag))
        self.assertEqual((16, 1, expected_ch, expected_sr, 16), (fmt_size, audio_fmt, ch, sr, bps))
        self.assertEqual(expected_ch * 2, block_align)
        self.assertEqual(expected_sr * block_align, byte_rate)
        self.assertEqual(len(wav) - 44, data_size)
        self.assertEqual(36 + data_size, riff_size)
        pcm = wav[44:]
        self.assertEqual(0, len(pcm) % block_align)
        samples = struct.unpack(f'<{len(pcm) // 2}h', pcm)
        nonzero = sum(1 for sample in samples if abs(sample) > 100)
        self.assertGreater(nonzero, len(samples) // 3, 'decoded WAV should contain real non-zero sine-wave PCM')

    def test_real_m4a_decodes_to_valid_16bit_pcm_wav(self):
        wav = wmf_aac.decode_aac_to_wav(self.m4a, content_type='audio/mp4')
        self._assert_valid_wav(wav)

    def test_real_adts_aac_decodes_to_valid_16bit_pcm_wav(self):
        wav = wmf_aac.decode_aac_to_wav(self.adts, content_type='audio/aac')
        self._assert_valid_wav(wav)

    def test_corrupt_bytes_and_pcm_cap_raise_wmf_error_cleanly(self):
        with self.assertRaises(wmf_aac.WmfAacError):
            wmf_aac.decode_aac_to_wav(b'not-a-valid-aac-stream' * 20, content_type='audio/mp4')
        with self.assertRaises(wmf_aac.WmfAacError):
            wmf_aac.decode_aac_to_wav(self.m4a, content_type='audio/mp4', max_pcm_bytes=128)


if __name__ == '__main__':
    unittest.main()
