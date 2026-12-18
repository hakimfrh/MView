"""
Audio Engine Module
Provides real-time audio analysis, VU metering (Mic & Master Output Volume),
ballistic physics damping, native Windows WASAPI Loopback capture,
and high-resolution customizable FFT frequency spectrum analysis
with selectable algorithms (Pink-Noise Balanced, Logarithmic, Mel-Scale, Linear, Bark).
"""

import threading
import time
import math
from typing import List, Dict, Optional, Tuple, Callable
import numpy as np
import sounddevice as sd

# Native Windows WASAPI CoreAudio & PyCAW Integration
try:
    from pycaw.pycaw import AudioUtilities, IAudioMeterInformation, IAudioClient
    from comtypes import CLSCTX_ALL, GUID, COMMETHOD, HRESULT, POINTER, IUnknown
    import comtypes
    import ctypes
    from ctypes import c_uint32, c_int64

    class IAudioCaptureClient(IUnknown):
        _iid_ = GUID('{C8ADBD64-E71E-48A0-A4DE-185C395CD317}')
        _methods_ = [
            COMMETHOD([], HRESULT, 'GetBuffer',
                      (['out'], POINTER(POINTER(ctypes.c_byte)), 'ppData'),
                      (['out'], POINTER(c_uint32), 'pNumFramesToRead'),
                      (['out'], POINTER(c_uint32), 'pdwFlags'),
                      (['out'], POINTER(c_int64), 'pu64DevicePosition'),
                      (['out'], POINTER(c_int64), 'pu64QPCPosition')),
            COMMETHOD([], HRESULT, 'ReleaseBuffer',
                      (['in'], c_uint32, 'NumFramesRead')),
            COMMETHOD([], HRESULT, 'GetNextPacketSize',
                      (['out'], POINTER(c_uint32), 'pNumFramesInNextPacket'))
        ]
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False


class WasapiLoopbackCapture(threading.Thread):
    """
    Native Windows WASAPI Loopback Audio Capture thread.
    Captures live output audio directly from any active playback endpoint
    (Default Speakers, Headphones, HDMI audio, or specific render devices)
    with zero-driver requirement (no Stereo Mix or virtual cables needed).
    """
    def __init__(self, device_id: Optional[str] = None, callback: Optional[Callable[[np.ndarray, int], None]] = None):
        super().__init__(name="WasapiLoopbackThread", daemon=True)
        self.device_id = device_id
        self.callback = callback
        self._stop_event = threading.Event()

    def run(self):
        if not PYCAW_AVAILABLE:
            return
        comtypes.CoInitialize()
        try:
            device_enumerator = AudioUtilities.GetDeviceEnumerator()
            dev = None
            if self.device_id and self.device_id != "default":
                try:
                    dev = device_enumerator.GetDevice(self.device_id)
                except Exception:
                    dev = None

            if dev is None:
                spk = AudioUtilities.GetSpeakers()
                dev = spk._dev

            client_ptr = dev.Activate(IAudioClient._iid_, CLSCTX_ALL, None)
            client = client_ptr.QueryInterface(IAudioClient)

            p_fmt = client.GetMixFormat()
            fmt = p_fmt.contents
            samplerate = int(fmt.nSamplesPerSec)
            channels = int(fmt.nChannels)
            bits = int(fmt.wBitsPerSample)
            block_align = int(fmt.nBlockAlign)

            AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
            hnsRequestedDuration = 10000000  # 1 second buffer
            client.Initialize(0, AUDCLNT_STREAMFLAGS_LOOPBACK, hnsRequestedDuration, 0, p_fmt, None)
            cap_ptr = client.GetService(IAudioCaptureClient._iid_)
            capture = cap_ptr.QueryInterface(IAudioCaptureClient)
            client.Start()

            while not self._stop_event.is_set():
                try:
                    size = capture.GetNextPacketSize()
                except Exception:
                    break

                if size == 0:
                    time.sleep(0.005)
                    continue

                while size > 0 and not self._stop_event.is_set():
                    try:
                        data_ptr, num_frames, flags, dev_pos, qpc_pos = capture.GetBuffer()
                    except Exception:
                        break

                    if num_frames > 0:
                        if flags & 1:  # AUDCLNT_BUFFERFLAGS_SILENT
                            mono = np.zeros(num_frames, dtype=np.float32)
                        else:
                            byte_count = num_frames * block_align
                            buf = ctypes.string_at(data_ptr, byte_count)
                            if bits == 32:
                                samples = np.frombuffer(buf, dtype=np.float32)
                            elif bits == 16:
                                samples = np.frombuffer(buf, dtype=np.int16).astype(np.float32) * (1.0 / 32768.0)
                            else:
                                samples = np.zeros(num_frames * channels, dtype=np.float32)

                            if channels > 1 and len(samples) == num_frames * channels:
                                mono = samples.reshape(num_frames, channels).mean(axis=1)
                            else:
                                mono = samples[:num_frames]

                        if self.callback and len(mono) > 0:
                            self.callback(mono, samplerate)

                        try:
                            capture.ReleaseBuffer(num_frames)
                        except Exception:
                            pass

                    try:
                        size = capture.GetNextPacketSize()
                    except Exception:
                        break

                time.sleep(0.005)

            try:
                client.Stop()
            except Exception:
                pass
        except Exception:
            pass
        finally:
            try:
                comtypes.CoUninitialize()
            except Exception:
                pass

    def stop(self):
        self._stop_event.set()
        self.join(timeout=0.6)


class AudioChannelState:
    def __init__(self, num_bands: int = 64):
        self.rms: float = 0.0          # 0.0 to 1.0
        self.peak: float = 0.0         # 0.0 to 1.0
        self.db: float = -60.0         # -60 dB to 0 dB
        self.vu_needle: float = 0.0    # Ballistic damped needle position (0.0 to 1.0)
        self.peak_hold: float = 0.0    # Peak hold indicator (0.0 to 1.0)
        self.peak_hold_timer: float = 0.0
        self.fft_bands: np.ndarray = np.zeros(num_bands, dtype=np.float32)


class AudioEngine:
    def __init__(self, default_bands: int = 64):
        self._lock = threading.Lock()
        self._running = False
        self.num_bands = default_bands

        # States (64 bands high-resolution by default)
        self.mic_state = AudioChannelState(self.num_bands)
        self.output_state = AudioChannelState(self.num_bands)

        # Gain & VU Meter settings
        self.mic_gain: float = 1.8
        self.output_gain: float = 1.0

        # Spectrum Algorithm & EQ Settings
        # Options: "pink_noise", "logarithmic", "mel", "linear", "bark"
        self.spectrum_algorithm: str = "pink_noise"
        self.treble_boost: float = 0.85           # Tilt slope compensation
        self.spectrum_gain: float = 1.0           # Overall spectrum height multiplier
        self.spectrum_dynamic_range: float = 40.0 # Dynamic range in dB

        # Ballistic physics settings
        self.attack_speed: float = 0.45       # Needle rise factor
        self.decay_speed: float = 0.12        # Needle fall factor (damping)
        self.peak_hold_duration: float = 0.7  # Seconds before peak drop
        self.peak_fall_speed: float = 0.08

        # Devices & Streams
        self.selected_mic_device: Optional[int] = None
        self.selected_output_device: Optional[int] = 0
        self._mic_stream: Optional[sd.InputStream] = None
        self._output_stream: Optional[sd.InputStream] = None
        self._wasapi_loopback: Optional[WasapiLoopbackCapture] = None

        # Ring buffer for output audio (ensures exact 1024-point FFT at all times)
        self._output_ring_buffer = np.zeros(1024, dtype=np.float32)
        self._last_output_block_time = time.time()

        # PyCAW Master Peak Meter fallback
        self._pycaw_meter = None
        self._init_pycaw()

        # Background processing thread
        self._proc_thread: Optional[threading.Thread] = None
        self._last_tick = time.time()

        # FFT Performance Precomputations & Cache
        self._hann_window = np.hanning(1024).astype(np.float32)
        self._fft_cache_key = None
        self._cached_slices: List[Tuple[int, int]] = []
        self._cached_weights: np.ndarray = np.empty(0, dtype=np.float32)
        self._synth_nb = 0
        self._synth_shape: np.ndarray = np.empty(0, dtype=np.float32)
        self._synth_phase: np.ndarray = np.empty(0, dtype=np.float32)
        self._init_synth_curves()

    def _init_synth_curves(self):
        nb = self.num_bands
        spread = max(1.0, nb * 0.12)
        i_arr = np.arange(nb, dtype=np.float32)
        h1 = np.exp(-np.abs(i_arr - int(nb * 0.20)) / spread)
        h2 = 0.85 * np.exp(-np.abs(i_arr - int(nb * 0.55)) / spread)
        h3 = 0.70 * np.exp(-np.abs(i_arr - int(nb * 0.85)) / spread)
        self._synth_shape = np.maximum(h1, np.maximum(h2, h3)).astype(np.float32)
        self._synth_phase = (i_arr * 0.8).astype(np.float32)
        self._synth_nb = nb

    def _init_pycaw(self):
        if not PYCAW_AVAILABLE:
            return
        try:
            spk = AudioUtilities.GetSpeakers()
            if hasattr(spk, '_dev'):
                meter_iface = spk._dev.Activate(IAudioMeterInformation._iid_, CLSCTX_ALL, None)
                self._pycaw_meter = meter_iface.QueryInterface(IAudioMeterInformation)
        except Exception:
            self._pycaw_meter = None

    @staticmethod
    def get_input_devices() -> List[Dict]:
        """Returns list of available audio input devices (Microphones)"""
        result = []
        try:
            devices = sd.query_devices()
            for idx, dev in enumerate(devices):
                if dev['max_input_channels'] > 0:
                    result.append({
                        'index': idx,
                        'name': dev['name'],
                        'hostapi': dev['hostapi'],
                        'channels': dev['max_input_channels'],
                        'default_samplerate': dev['default_samplerate']
                    })
        except Exception:
            pass
        return result

    @classmethod
    def get_output_devices(cls) -> List[Dict]:
        """
        Returns list of available audio output / loopback devices.
        Device 0 is always 'Default Windows Audio (What You Hear)'.
        Followed by active hardware playback endpoints (WASAPI Loopback),
        and any available physical recording loopbacks (e.g. Stereo Mix).
        """
        devices = [
            {
                'index': 0,
                'type': 'wasapi_default',
                'id': 'default',
                'name': 'Default Windows Output (What You Hear)',
                'channels': 2,
                'default_samplerate': 48000
            }
        ]

        idx = 1
        # Enumerate active WASAPI render endpoints
        if PYCAW_AVAILABLE:
            try:
                from pycaw.constants import AudioDeviceState
                comtypes.CoInitialize()
                all_devs = AudioUtilities.GetAllDevices()
                for d in all_devs:
                    if d.state == AudioDeviceState.Active and d.id.startswith('{0.0.0.'):
                        devices.append({
                            'index': idx,
                            'type': 'wasapi_endpoint',
                            'id': d.id,
                            'name': f"{d.FriendlyName} [WASAPI]",
                            'channels': 2,
                            'default_samplerate': 48000
                        })
                        idx += 1
                comtypes.CoUninitialize()
            except Exception:
                pass

        # Also include any SoundDevice input devices that are Stereo Mix or recording loopbacks
        try:
            sd_devs = sd.query_devices()
            for s_idx, d in enumerate(sd_devs):
                if d['max_input_channels'] > 0 and 'stereo mix' in d['name'].lower():
                    devices.append({
                        'index': idx,
                        'type': 'sd_input',
                        'id': s_idx,
                        'name': f"{d['name']} [Stereo Mix]",
                        'channels': d['max_input_channels'],
                        'default_samplerate': d['default_samplerate']
                    })
                    idx += 1
        except Exception:
            pass

        return devices

    def start(self):
        if self._running:
            return
        self._running = True

        # Auto-pick default mic
        if self.selected_mic_device is None:
            try:
                def_in = sd.query_devices(kind='input')
                self.selected_mic_device = def_in['index']
            except Exception:
                pass

        # Default output is always Index 0 (Default Windows Output)
        if self.selected_output_device is None:
            self.selected_output_device = 0

        self._start_mic_stream()
        self._start_output_stream()

        # Ballistic physics and idle decay thread
        self._proc_thread = threading.Thread(target=self._physics_loop, daemon=True, name="AudioPhysicsThread")
        self._proc_thread.start()

    def stop(self):
        self._running = False
        self._stop_mic_stream()
        self._stop_output_stream()
        if self._proc_thread and self._proc_thread.is_alive():
            self._proc_thread.join(timeout=1.0)

    def set_mic_device(self, device_index: int):
        self._stop_mic_stream()
        self.selected_mic_device = device_index
        if self._running:
            self._start_mic_stream()

    def set_output_device(self, device_index: int):
        self._stop_output_stream()
        self.selected_output_device = device_index
        if self._running:
            self._start_output_stream()

    def _start_mic_stream(self):
        if self.selected_mic_device is None:
            return
        try:
            self._mic_stream = sd.InputStream(
                device=self.selected_mic_device,
                channels=1,
                samplerate=44100,
                blocksize=1024,
                callback=self._mic_callback
            )
            self._mic_stream.start()
        except Exception:
            try:
                self._mic_stream = sd.InputStream(channels=1, samplerate=44100, blocksize=1024, callback=self._mic_callback)
                self._mic_stream.start()
            except Exception:
                self._mic_stream = None

    def _stop_mic_stream(self):
        if self._mic_stream:
            try:
                self._mic_stream.stop()
                self._mic_stream.close()
            except Exception:
                pass
            self._mic_stream = None

    def _start_output_stream(self):
        devices = self.get_output_devices()
        chosen = None
        for d in devices:
            if d['index'] == self.selected_output_device:
                chosen = d
                break
        if chosen is None:
            chosen = devices[0]
            self.selected_output_device = chosen['index']

        dev_type = chosen.get('type', 'wasapi_default')
        if dev_type == 'wasapi_default':
            try:
                self._wasapi_loopback = WasapiLoopbackCapture(
                    device_id=None,
                    callback=self._process_output_block
                )
                self._wasapi_loopback.start()
            except Exception:
                self._wasapi_loopback = None
        elif dev_type == 'wasapi_endpoint':
            try:
                self._wasapi_loopback = WasapiLoopbackCapture(
                    device_id=chosen['id'],
                    callback=self._process_output_block
                )
                self._wasapi_loopback.start()
            except Exception:
                self._wasapi_loopback = None
        elif dev_type == 'sd_input':
            try:
                self._output_stream = sd.InputStream(
                    device=chosen['id'],
                    channels=min(2, chosen.get('channels', 2)),
                    samplerate=int(chosen.get('default_samplerate', 44100)),
                    blocksize=1024,
                    callback=self._output_callback
                )
                self._output_stream.start()
            except Exception:
                self._output_stream = None

    def _stop_output_stream(self):
        if self._wasapi_loopback is not None:
            try:
                self._wasapi_loopback.stop()
            except Exception:
                pass
            self._wasapi_loopback = None

        if self._output_stream is not None:
            try:
                self._output_stream.stop()
                self._output_stream.close()
            except Exception:
                pass
            self._output_stream = None

    def _process_output_block(self, raw_mono: np.ndarray, samplerate: int = 48000):
        """Processes incoming audio packets from WASAPI Loopback or Stereo Mix into ring buffer & FFT"""
        try:
            self._last_output_block_time = time.time()
            n_in = len(raw_mono)
            if n_in >= 1024:
                self._output_ring_buffer[:] = raw_mono[-1024:]
            else:
                self._output_ring_buffer = np.roll(self._output_ring_buffer, -n_in)
                self._output_ring_buffer[-n_in:] = raw_mono

            # Apply output sensitivity gain
            gain = self.output_gain
            data = self._output_ring_buffer * gain

            # Vectorized Peak and RMS calculation
            peak = float(np.max(np.abs(data)))
            rms = float(np.sqrt(np.mean(data ** 2)))
            peak = min(1.0, max(0.0, peak))
            rms = min(1.0, max(0.0, rms))

            db = 20.0 * math.log10(max(1e-4, rms))
            db = max(-60.0, min(0.0, db))

            nb = self.num_bands
            bands = self._compute_fft_bands(data, nb, samplerate=samplerate)

            with self._lock:
                self.output_state.rms = rms
                self.output_state.peak = peak
                self.output_state.db = db
                if len(self.output_state.fft_bands) != nb:
                    self.output_state.fft_bands = np.zeros(nb, dtype=np.float32)

                # Snappy attack + smooth decay
                for i in range(nb):
                    target = bands[i]
                    if target > self.output_state.fft_bands[i]:
                        self.output_state.fft_bands[i] = 0.45 * self.output_state.fft_bands[i] + 0.55 * target
                    else:
                        self.output_state.fft_bands[i] = 0.82 * self.output_state.fft_bands[i] + 0.18 * target
        except Exception:
            pass

    def _output_callback(self, indata, frames, time_info, status):
        """Callback for physical SoundDevice loopbacks (e.g. Stereo Mix)"""
        try:
            if indata.ndim > 1:
                raw = np.mean(indata, axis=1)
            else:
                raw = indata
            self._process_output_block(raw, 44100)
        except Exception:
            pass

    def _mic_callback(self, indata, frames, time_info, status):
        try:
            raw = indata[:, 0]
            # Apply mic gain to audio data for responsive voice FFT
            data = raw * self.mic_gain
            peak = float(np.max(np.abs(data)))
            rms = float(np.sqrt(np.mean(data ** 2)))
            peak = min(1.0, max(0.0, peak))
            rms = min(1.0, max(0.0, rms))

            db = 20.0 * math.log10(max(1e-4, rms))
            db = max(-60.0, min(0.0, db))

            nb = self.num_bands
            bands = self._compute_fft_bands(data, nb, samplerate=44100)

            with self._lock:
                self.mic_state.rms = rms
                self.mic_state.peak = peak
                self.mic_state.db = db
                if len(self.mic_state.fft_bands) != nb:
                    self.mic_state.fft_bands = np.zeros(nb, dtype=np.float32)
                # Snappy attack + smooth decay
                for i in range(nb):
                    target = bands[i]
                    if target > self.mic_state.fft_bands[i]:
                        self.mic_state.fft_bands[i] = 0.45 * self.mic_state.fft_bands[i] + 0.55 * target
                    else:
                        self.mic_state.fft_bands[i] = 0.82 * self.mic_state.fft_bands[i] + 0.18 * target
        except Exception:
            pass

    def set_num_bands(self, bands: int):
        """Dynamically configure master FFT band resolution (4 to 128)"""
        b = max(4, min(128, int(bands)))
        with self._lock:
            self.num_bands = b
            self.mic_state.fft_bands = np.zeros(b, dtype=np.float32)
            self.output_state.fft_bands = np.zeros(b, dtype=np.float32)
            self._init_synth_curves()

    def _get_frequency_edges(self, num_bands: int, algorithm: str, f_min: float = 35.0, f_max: float = 14000.0) -> np.ndarray:
        """Calculates band edges based on chosen frequency algorithm"""
        if algorithm == "linear":
            return np.linspace(f_min, f_max, num_bands + 1)
        elif algorithm == "mel":
            mel_min = 2595.0 * np.log10(1.0 + f_min / 700.0)
            mel_max = 2595.0 * np.log10(1.0 + f_max / 700.0)
            mels = np.linspace(mel_min, mel_max, num_bands + 1)
            return 700.0 * (10.0 ** (mels / 2595.0) - 1.0)
        elif algorithm == "bark":
            sample_f = np.linspace(f_min, f_max, 3000)
            sample_b = 13.0 * np.arctan(0.00076 * sample_f) + 3.5 * np.arctan((sample_f / 7500.0) ** 2)
            barks = np.linspace(sample_b[0], sample_b[-1], num_bands + 1)
            return np.interp(barks, sample_b, sample_f)
        else:  # "pink_noise" or "logarithmic"
            return np.logspace(np.log10(f_min), np.log10(f_max), num_bands + 1)

    def _get_or_compute_fft_metadata(self, num_bands: int, algo: str, samplerate: int = 48000) -> Tuple[List[Tuple[int, int]], np.ndarray]:
        """Precomputes frequency bin slices and weighting factors with caching for ultra-low CPU overhead"""
        cache_key = (num_bands, algo, samplerate, round(self.treble_boost, 3), round(self.spectrum_gain, 3))
        if self._fft_cache_key == cache_key and len(self._cached_slices) == num_bands:
            return self._cached_slices, self._cached_weights

        fft_freqs = np.fft.rfftfreq(1024, 1.0 / float(samplerate))
        freq_edges = self._get_frequency_edges(num_bands, algo)
        slices = []
        weights = np.zeros(num_bands, dtype=np.float32)

        for i in range(num_bands):
            f_start = freq_edges[i]
            f_end = freq_edges[i + 1]
            center_f = float(np.sqrt(max(1.0, f_start * f_end)))

            s_idx = int(np.searchsorted(fft_freqs, f_start))
            e_idx = int(np.searchsorted(fft_freqs, f_end))
            if e_idx <= s_idx:
                e_idx = s_idx + 1
            slices.append((s_idx, e_idx))

            if algo == "pink_noise":
                w = float((center_f / 160.0) ** self.treble_boost) * self.spectrum_gain
            elif algo in ("logarithmic", "mel", "bark"):
                w = float((center_f / 400.0) ** (self.treble_boost * 0.6)) * self.spectrum_gain
            else:
                w = 1.0 * self.spectrum_gain
            weights[i] = w

        self._fft_cache_key = cache_key
        self._cached_slices = slices
        self._cached_weights = weights
        return slices, weights

    def _compute_fft_bands(self, audio_data: np.ndarray, num_bands: int = 18, algorithm: Optional[str] = None, samplerate: int = 48000) -> np.ndarray:
        """
        Ultra-fast vectorized FFT computation with precomputed bin slices (< 0.25ms).
        Replaces repeated dynamic window allocations and boolean array indexing.
        """
        algo = algorithm or self.spectrum_algorithm
        try:
            n = len(audio_data)
            if n != 1024:
                if n < 64:
                    return np.zeros(num_bands, dtype=np.float32)
                hann = np.hanning(n).astype(np.float32)
                windowed = audio_data * hann
            else:
                windowed = audio_data * self._hann_window

            fft_raw = np.abs(np.fft.rfft(windowed))
            fft_mag = fft_raw * (2.0 / n)

            slices, weights = self._get_or_compute_fft_metadata(num_bands, algo, samplerate)

            band_values = np.empty(num_bands, dtype=np.float32)
            for i, (s_idx, e_idx) in enumerate(slices):
                band_values[i] = np.mean(fft_mag[s_idx:e_idx])

            band_values *= weights

            # Vectorized dBFS mapping and normalization
            dyn = self.spectrum_dynamic_range
            np.maximum(1e-5, band_values, out=band_values)
            np.log10(band_values, out=band_values)
            band_values = (band_values * 20.0 + dyn + 4.0) / dyn
            np.clip(band_values, 0.0, 1.0, out=band_values)

            return band_values
        except Exception:
            return np.zeros(num_bands, dtype=np.float32)

    def _physics_loop(self):
        """Runs at ~60 Hz to update analog needle ballistics, peak-hold decay, and silent dropoff"""
        while self._running:
            now = time.time()
            dt = max(0.005, now - self._last_tick)
            self._last_tick = now

            has_active_output = (self._wasapi_loopback is not None and self._wasapi_loopback.is_alive()) or (self._output_stream is not None)

            if has_active_output:
                # If no audio frames arrived recently (silence or paused playback), smoothly decay levels
                if (now - self._last_output_block_time) > 0.08:
                    with self._lock:
                        self.output_state.peak = max(0.0, self.output_state.peak * 0.90)
                        self.output_state.rms = max(0.0, self.output_state.rms * 0.85)
                        self.output_state.db = max(-60.0, self.output_state.db - 2.0)
                        self.output_state.fft_bands *= 0.82
            elif self._pycaw_meter is not None:
                # Fallback to PyCAW peak meter only when no loopback engine is present
                try:
                    raw_peak = float(self._pycaw_meter.GetPeakValue()) * self.output_gain
                    raw_peak = min(1.0, max(0.0, raw_peak))
                    db = 20.0 * math.log10(max(1e-4, raw_peak))
                    with self._lock:
                        self.output_state.peak = raw_peak
                        self.output_state.rms = raw_peak * 0.75
                        self.output_state.db = max(-60.0, min(0.0, db))
                        nb = self.num_bands
                        if getattr(self, '_synth_nb', 0) != nb or len(self.output_state.fft_bands) != nb:
                            self._init_synth_curves()
                            self.output_state.fft_bands = np.zeros(nb, dtype=np.float32)
                        sin_wave = 0.7 + 0.3 * np.sin(now * 10.0 + self._synth_phase)
                        target = np.clip(raw_peak * self._synth_shape * sin_wave, 0.0, 1.0)
                        self.output_state.fft_bands = 0.65 * self.output_state.fft_bands + 0.35 * target
                except Exception:
                    pass

            # Update ballistic damping for both Mic & Output
            with self._lock:
                for ch in (self.mic_state, self.output_state):
                    target_val = ch.rms  # Analog needle tracks RMS

                    # Needle Rise vs Decay
                    if target_val > ch.vu_needle:
                        ch.vu_needle += (target_val - ch.vu_needle) * self.attack_speed
                    else:
                        ch.vu_needle += (target_val - ch.vu_needle) * self.decay_speed
                    ch.vu_needle = max(0.0, min(1.0, ch.vu_needle))

                    # Peak Hold
                    if ch.peak >= ch.peak_hold:
                        ch.peak_hold = ch.peak
                        ch.peak_hold_timer = now
                    else:
                        if (now - ch.peak_hold_timer) > self.peak_hold_duration:
                            ch.peak_hold = max(0.0, ch.peak_hold - self.peak_fall_speed)

            time.sleep(0.016)

    def get_mic_metrics(self) -> Tuple[float, float, float, float, np.ndarray]:
        """Returns: (rms, peak, vu_needle, peak_hold, fft_bands)"""
        with self._lock:
            return (
                self.mic_state.rms,
                self.mic_state.peak,
                self.mic_state.vu_needle,
                self.mic_state.peak_hold,
                self.mic_state.fft_bands.copy()
            )

    def get_output_metrics(self) -> Tuple[float, float, float, float, np.ndarray]:
        """Returns: (rms, peak, vu_needle, peak_hold, fft_bands)"""
        with self._lock:
            return (
                self.output_state.rms,
                self.output_state.peak,
                self.output_state.vu_needle,
                self.output_state.peak_hold,
                self.output_state.fft_bands.copy()
            )
