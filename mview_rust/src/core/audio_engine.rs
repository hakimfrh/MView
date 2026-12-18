//! Real-Time Audio Engine (WASAPI Loopback + Microphone + 5-Mode FFT Spectrum + Ballistic VU)

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread;
use std::time::Duration;

use cpal::traits::{DeviceTrait, HostTrait, StreamTrait};
use cpal::{SampleFormat, StreamConfig};
use parking_lot::{Mutex, RwLock};
use rustfft::{num_complex::Complex, FftPlanner};

const FFT_SIZE: usize = 2048;
const MAX_BANDS: usize = 64;

#[derive(Debug, Clone)]
pub struct AudioDeviceInfo {
    pub index: usize,
    pub name: String,
}

#[derive(Debug, Clone)]
pub struct AudioConfig {
    pub output_gain: f32,
    pub mic_gain: f32,
    pub treble_boost: f32,
    pub dynamic_range: f32,
    pub decay_speed: f32,
    pub spec_source: String, // "output" | "mic" | "split" | "mix"
    pub algorithm: String,   // "pink_noise" | "logarithmic" | "mel" | "linear" | "bark"
    pub auto_gain_output: bool,
    pub auto_gain_mic: bool,
}

impl Default for AudioConfig {
    fn default() -> Self {
        Self {
            output_gain: 1.0,
            mic_gain: 1.8,
            treble_boost: 0.75,
            dynamic_range: 36.0,
            decay_speed: 0.18,
            spec_source: "output".to_string(),
            algorithm: "pink_noise".to_string(),
            auto_gain_output: true,
            auto_gain_mic: true,
        }
    }
}

#[derive(Debug, Clone)]
pub struct AudioSnapshot {
    pub out_vu: f32,       // 0.0..=1.0
    pub out_peak: f32,     // 0.0..=1.0
    pub mic_vu: f32,       // 0.0..=1.0
    pub mic_peak: f32,     // 0.0..=1.0
    pub agc_out_gain: f32,
    pub agc_mic_gain: f32,
    pub spectrum: Vec<f32>, // 32 bands, 0.0..=1.0
    pub spectrum_peaks: Vec<f32>,
}

impl Default for AudioSnapshot {
    fn default() -> Self {
        Self {
            out_vu: 0.0,
            out_peak: 0.0,
            mic_vu: 0.0,
            mic_peak: 0.0,
            agc_out_gain: 1.0,
            agc_mic_gain: 1.0,
            spectrum: vec![0.0; MAX_BANDS],
            spectrum_peaks: vec![0.0; MAX_BANDS],
        }
    }
}

pub struct AudioEngine {
    snapshot: Arc<RwLock<AudioSnapshot>>,
    config: Arc<RwLock<AudioConfig>>,
    running: Arc<AtomicBool>,
    out_ring: Arc<Mutex<Vec<f32>>>,
    mic_ring: Arc<Mutex<Vec<f32>>>,
    restart_flag: Arc<AtomicBool>,
    selected_out_name: Arc<RwLock<Option<String>>>,
    selected_mic_name: Arc<RwLock<Option<String>>>,
}

impl AudioEngine {
    pub fn start(initial_cfg: AudioConfig) -> Self {
        let snapshot = Arc::new(RwLock::new(AudioSnapshot::default()));
        let config = Arc::new(RwLock::new(initial_cfg));
        let running = Arc::new(AtomicBool::new(true));
        let out_ring = Arc::new(Mutex::new(vec![0.0f32; FFT_SIZE]));
        let mic_ring = Arc::new(Mutex::new(vec![0.0f32; FFT_SIZE]));
        let restart_flag = Arc::new(AtomicBool::new(true));
        let selected_out_name: Arc<RwLock<Option<String>>> = Arc::new(RwLock::new(None));
        let selected_mic_name: Arc<RwLock<Option<String>>> = Arc::new(RwLock::new(None));

        // Audio capture manager thread
        let cap_run = running.clone();
        let cap_restart = restart_flag.clone();
        let cap_out_ring = out_ring.clone();
        let cap_mic_ring = mic_ring.clone();
        let cap_out_name = selected_out_name.clone();
        let cap_mic_name = selected_mic_name.clone();

        thread::spawn(move || {
            let host = cpal::default_host();
            let mut out_stream: Option<cpal::Stream> = None;
            let mut mic_stream: Option<cpal::Stream> = None;
            let mut active_out_name: Option<String> = None;
            let mut active_mic_name: Option<String> = None;
            let mut poll_ticks: u32 = 0;

            while cap_run.load(Ordering::Relaxed) {
                poll_ticks = poll_ticks.wrapping_add(1);
                // Every ~1s, check if Windows default output/input device changed (e.g. headset plugged in)
                if poll_ticks % 5 == 0 {
                    if cap_out_name.read().is_none() {
                        let cur_def = host.default_output_device().and_then(|d| d.name().ok());
                        if cur_def != active_out_name {
                            cap_restart.store(true, Ordering::SeqCst);
                        }
                    }
                    if cap_mic_name.read().is_none() {
                        let cur_def = host.default_input_device().and_then(|d| d.name().ok());
                        if cur_def != active_mic_name {
                            cap_restart.store(true, Ordering::SeqCst);
                        }
                    }
                }

                if cap_restart.swap(false, Ordering::SeqCst) {
                    drop(out_stream.take());
                    drop(mic_stream.take());
                    cap_out_ring.lock().fill(0.0);
                    cap_mic_ring.lock().fill(0.0);

                    // 1. Output Loopback stream
                    let out_dev = {
                        let target = cap_out_name.read().clone();
                        if let Some(name) = target {
                            host.output_devices()
                                .ok()
                                .and_then(|mut d| d.find(|dev| dev.name().ok().as_deref() == Some(name.as_str())))
                                .or_else(|| host.default_output_device())
                        } else {
                            host.default_output_device()
                        }
                    };
                    active_out_name = out_dev.as_ref().and_then(|d| d.name().ok());

                    if let Some(dev) = out_dev {
                        if let Ok(cfg) = dev.default_output_config() {
                            let ring = cap_out_ring.clone();
                            let err_flag = cap_restart.clone();
                            let channels = cfg.channels() as usize;
                            let sc: StreamConfig = cfg.clone().into();
                            let stream = match cfg.sample_format() {
                                SampleFormat::F32 => dev.build_input_stream(
                                    &sc,
                                    move |data: &[f32], _| push_mono_f32(&ring, data, channels),
                                    move |_| {
                                        err_flag.store(true, Ordering::SeqCst);
                                    },
                                    None,
                                ),
                                SampleFormat::I16 => dev.build_input_stream(
                                    &sc,
                                    move |data: &[i16], _| push_mono_i16(&ring, data, channels),
                                    move |_| {
                                        err_flag.store(true, Ordering::SeqCst);
                                    },
                                    None,
                                ),
                                _ => Err(cpal::BuildStreamError::StreamConfigNotSupported),
                            };
                            if let Ok(s) = stream {
                                let _ = s.play();
                                out_stream = Some(s);
                            }
                        }
                    }

                    // 2. Mic Input stream
                    let mic_dev = {
                        let target = cap_mic_name.read().clone();
                        if let Some(name) = target {
                            host.input_devices()
                                .ok()
                                .and_then(|mut d| d.find(|dev| dev.name().ok().as_deref() == Some(name.as_str())))
                                .or_else(|| host.default_input_device())
                        } else {
                            host.default_input_device()
                        }
                    };
                    active_mic_name = mic_dev.as_ref().and_then(|d| d.name().ok());

                    if let Some(dev) = mic_dev {
                        if let Ok(cfg) = dev.default_input_config() {
                            let ring = cap_mic_ring.clone();
                            let err_flag = cap_restart.clone();
                            let channels = cfg.channels() as usize;
                            let sc: StreamConfig = cfg.clone().into();
                            let stream = match cfg.sample_format() {
                                SampleFormat::F32 => dev.build_input_stream(
                                    &sc,
                                    move |data: &[f32], _| push_mono_f32(&ring, data, channels),
                                    move |_| {
                                        err_flag.store(true, Ordering::SeqCst);
                                    },
                                    None,
                                ),
                                SampleFormat::I16 => dev.build_input_stream(
                                    &sc,
                                    move |data: &[i16], _| push_mono_i16(&ring, data, channels),
                                    move |_| {
                                        err_flag.store(true, Ordering::SeqCst);
                                    },
                                    None,
                                ),
                                _ => Err(cpal::BuildStreamError::StreamConfigNotSupported),
                            };
                            if let Ok(s) = stream {
                                let _ = s.play();
                                mic_stream = Some(s);
                            }
                        }
                    }
                }
                thread::sleep(Duration::from_millis(200));
            }
        });

        // DSP / FFT processing thread (~40 Hz)
        let dsp_run = running.clone();
        let dsp_snap = snapshot.clone();
        let dsp_cfg = config.clone();
        let dsp_out = out_ring.clone();
        let dsp_mic = mic_ring.clone();

        thread::spawn(move || {
            let mut planner = FftPlanner::<f32>::new();
            let fft = planner.plan_fft_forward(FFT_SIZE);
            let hann: Vec<f32> = (0..FFT_SIZE)
                .map(|i| {
                    0.5 * (1.0 - (2.0 * std::f32::consts::PI * i as f32 / (FFT_SIZE - 1) as f32).cos())
                })
                .collect();

            let mut out_vu = 0.0f32;
            let mut out_peak = 0.0f32;
            let mut out_peak_hold = 0u32;
            let mut mic_vu = 0.0f32;
            let mut mic_peak = 0.0f32;
            let mut mic_peak_hold = 0u32;

            let mut smooth_spec = vec![0.0f32; MAX_BANDS];
            let mut peak_spec = vec![0.0f32; MAX_BANDS];
            let mut agc_out_env = 0.12f32;
            let mut agc_mic_env = 0.12f32;

            while dsp_run.load(Ordering::Relaxed) {
                let cfg = dsp_cfg.read().clone();
                let out_samples = dsp_out.lock().clone();
                let mic_samples = dsp_mic.lock().clone();

                let raw_out_rms = calc_rms(&out_samples);
                let raw_mic_rms = calc_rms(&mic_samples);

                // Adaptive Auto Gain Control (AGC) with noise floor gate
                const NOISE_FLOOR: f32 = 0.0004;
                if raw_out_rms > NOISE_FLOOR {
                    if raw_out_rms > agc_out_env {
                        agc_out_env = agc_out_env * 0.75 + raw_out_rms * 0.25;
                    } else {
                        agc_out_env = agc_out_env * 0.985 + raw_out_rms * 0.015;
                    }
                }
                if raw_mic_rms > NOISE_FLOOR {
                    if raw_mic_rms > agc_mic_env {
                        agc_mic_env = agc_mic_env * 0.75 + raw_mic_rms * 0.25;
                    } else {
                        agc_mic_env = agc_mic_env * 0.985 + raw_mic_rms * 0.015;
                    }
                }

                let agc_out = if cfg.auto_gain_output {
                    (0.22 / agc_out_env.max(0.004)).clamp(0.5, 25.0)
                } else {
                    1.0
                };
                let agc_mic = if cfg.auto_gain_mic {
                    (0.20 / agc_mic_env.max(0.005)).clamp(0.5, 20.0)
                } else {
                    1.0
                };

                let eff_out_gain = cfg.output_gain * agc_out;
                let eff_mic_gain = cfg.mic_gain * agc_mic;

                // RMS VU calculation
                let out_rms = raw_out_rms * eff_out_gain * 3.2;
                let mic_rms = raw_mic_rms * eff_mic_gain * 3.2;

                let out_target = out_rms.clamp(0.0, 1.0);
                let mic_target = mic_rms.clamp(0.0, 1.0);

                out_vu = ballistic(out_vu, out_target, 0.55, cfg.decay_speed);
                mic_vu = ballistic(mic_vu, mic_target, 0.55, cfg.decay_speed);

                if out_vu >= out_peak {
                    out_peak = out_vu;
                    out_peak_hold = 15;
                } else if out_peak_hold > 0 {
                    out_peak_hold -= 1;
                } else {
                    out_peak = (out_peak - 0.025).max(out_vu);
                }

                if mic_vu >= mic_peak {
                    mic_peak = mic_vu;
                    mic_peak_hold = 15;
                } else if mic_peak_hold > 0 {
                    mic_peak_hold -= 1;
                } else {
                    mic_peak = (mic_peak - 0.025).max(mic_vu);
                }

                // FFT Spectrum
                let out_bins = compute_fft_bands(&fft, &hann, &out_samples, &cfg, eff_out_gain);
                let mic_bins = compute_fft_bands(&fft, &hann, &mic_samples, &cfg, eff_mic_gain);

                let mut raw_bands = vec![0.0f32; MAX_BANDS];
                match cfg.spec_source.as_str() {
                    "mic" => raw_bands.copy_from_slice(&mic_bins),
                    "split" => {
                        let half = MAX_BANDS / 2;
                        for i in 0..half {
                            raw_bands[i] = out_bins[i * 2];
                            raw_bands[half + i] = mic_bins[i * 2];
                        }
                    }
                    "mix" => {
                        for i in 0..MAX_BANDS {
                            raw_bands[i] = out_bins[i].max(mic_bins[i]);
                        }
                    }
                    _ => raw_bands.copy_from_slice(&out_bins),
                }

                for i in 0..MAX_BANDS {
                    smooth_spec[i] = ballistic(smooth_spec[i], raw_bands[i], 0.65, cfg.decay_speed);
                    if smooth_spec[i] >= peak_spec[i] {
                        peak_spec[i] = smooth_spec[i];
                    } else {
                        peak_spec[i] = (peak_spec[i] - 0.02).max(smooth_spec[i]);
                    }
                }

                {
                    let mut w = dsp_snap.write();
                    w.out_vu = out_vu;
                    w.out_peak = out_peak;
                    w.mic_vu = mic_vu;
                    w.mic_peak = mic_peak;
                    w.agc_out_gain = agc_out;
                    w.agc_mic_gain = agc_mic;
                    w.spectrum.copy_from_slice(&smooth_spec);
                    w.spectrum_peaks.copy_from_slice(&peak_spec);
                }

                thread::sleep(Duration::from_millis(25));
            }
        });

        Self {
            snapshot,
            config,
            running,
            out_ring,
            mic_ring,
            restart_flag,
            selected_out_name,
            selected_mic_name,
        }
    }

    pub fn list_output_devices() -> Vec<AudioDeviceInfo> {
        let host = cpal::default_host();
        host.output_devices()
            .map(|devs| {
                devs.enumerate()
                    .filter_map(|(i, d)| d.name().ok().map(|name| AudioDeviceInfo { index: i, name }))
                    .collect()
            })
            .unwrap_or_default()
    }

    pub fn list_input_devices() -> Vec<AudioDeviceInfo> {
        let host = cpal::default_host();
        host.input_devices()
            .map(|devs| {
                devs.enumerate()
                    .filter_map(|(i, d)| d.name().ok().map(|name| AudioDeviceInfo { index: i, name }))
                    .collect()
            })
            .unwrap_or_default()
    }

    pub fn set_devices(&self, out_name: Option<String>, mic_name: Option<String>) {
        *self.selected_out_name.write() = out_name;
        *self.selected_mic_name.write() = mic_name;
        self.restart_flag.store(true, Ordering::SeqCst);
    }

    pub fn update_config(&self, cfg: AudioConfig) {
        *self.config.write() = cfg;
    }

    pub fn snapshot(&self) -> AudioSnapshot {
        self.snapshot.read().clone()
    }
}

impl Drop for AudioEngine {
    fn drop(&mut self) {
        self.running.store(false, Ordering::SeqCst);
    }
}

fn push_mono_f32(ring: &Arc<Mutex<Vec<f32>>>, data: &[f32], channels: usize) {
    let mut r = ring.lock();
    let ch = channels.max(1);
    for frame in data.chunks(ch) {
        let sum: f32 = frame.iter().sum();
        let sample = sum / ch as f32;
        if r.len() >= FFT_SIZE {
            r.remove(0);
        }
        r.push(sample);
    }
}

fn push_mono_i16(ring: &Arc<Mutex<Vec<f32>>>, data: &[i16], channels: usize) {
    let mut r = ring.lock();
    let ch = channels.max(1);
    for frame in data.chunks(ch) {
        let sum: f32 = frame.iter().map(|&s| s as f32 / 32768.0).sum();
        let sample = sum / ch as f32;
        if r.len() >= FFT_SIZE {
            r.remove(0);
        }
        r.push(sample);
    }
}

fn calc_rms(samples: &[f32]) -> f32 {
    if samples.is_empty() {
        return 0.0;
    }
    let sum_sq: f32 = samples.iter().map(|&s| s * s).sum();
    (sum_sq / samples.len() as f32).sqrt()
}

fn ballistic(cur: f32, target: f32, attack: f32, decay: f32) -> f32 {
    if target > cur {
        cur + (target - cur) * attack
    } else {
        (cur - decay * 0.25).max(target).max(0.0)
    }
}

fn compute_fft_bands(
    fft: &Arc<dyn rustfft::Fft<f32>>,
    hann: &[f32],
    samples: &[f32],
    cfg: &AudioConfig,
    gain: f32,
) -> Vec<f32> {
    let mut buf: Vec<Complex<f32>> = samples
        .iter()
        .zip(hann.iter())
        .map(|(&s, &w)| Complex::new(s * w * gain, 0.0))
        .collect();
    buf.resize(FFT_SIZE, Complex::new(0.0, 0.0));
    fft.process(&mut buf);

    let nyquist_bins = FFT_SIZE / 2;
    let sample_rate = 44100.0f32;
    let hz_per_bin = sample_rate / FFT_SIZE as f32;
    let mut out = vec![0.0f32; MAX_BANDS];

    let min_hz = 35.0f32;
    let max_hz = 14000.0f32;

    for b in 0..MAX_BANDS {
        let t0 = b as f32 / MAX_BANDS as f32;
        let t1 = (b + 1) as f32 / MAX_BANDS as f32;

        let (f0, f1) = match cfg.algorithm.as_str() {
            "linear" => (min_hz + (max_hz - min_hz) * t0, min_hz + (max_hz - min_hz) * t1),
            "mel" => {
                let mel0 = hz_to_mel(min_hz);
                let mel1 = hz_to_mel(max_hz);
                (
                    mel_to_hz(mel0 + (mel1 - mel0) * t0),
                    mel_to_hz(mel0 + (mel1 - mel0) * t1),
                )
            }
            "bark" => {
                let b0 = hz_to_bark(min_hz);
                let b1 = hz_to_bark(max_hz);
                (
                    bark_to_hz(b0 + (b1 - b0) * t0),
                    bark_to_hz(b0 + (b1 - b0) * t1),
                )
            }
            _ => {
                // logarithmic & pink_noise
                (
                    min_hz * (max_hz / min_hz).powf(t0),
                    min_hz * (max_hz / min_hz).powf(t1),
                )
            }
        };

        let bin0 = ((f0 / hz_per_bin).floor() as usize).clamp(1, nyquist_bins - 1);
        let bin1 = ((f1 / hz_per_bin).ceil() as usize).clamp(bin0 + 1, nyquist_bins);

        let mut mag = 0.0f32;
        for bin in bin0..bin1 {
            mag = mag.max(buf[bin].norm() / (FFT_SIZE as f32 * 0.25));
        }

        // Pink-noise & treble tilt compensation
        let tilt = if cfg.algorithm == "pink_noise" {
            1.0 + t0 * (1.5 + cfg.treble_boost * 2.0)
        } else {
            1.0 + t0 * cfg.treble_boost * 1.5
        };
        let db = 20.0 * (mag * tilt + 1e-6).log10();
        let dyn_range = cfg.dynamic_range.max(12.0);
        let norm = ((db + dyn_range) / dyn_range).clamp(0.0, 1.0);
        out[b] = norm;
    }

    out
}

fn hz_to_mel(hz: f32) -> f32 {
    2595.0 * (1.0 + hz / 700.0).log10()
}
fn mel_to_hz(mel: f32) -> f32 {
    700.0 * (10.0f32.powf(mel / 2595.0) - 1.0)
}
fn hz_to_bark(hz: f32) -> f32 {
    13.0 * (0.00076 * hz).atan() + 3.5 * (hz / 7500.0).powi(2).atan()
}
fn bark_to_hz(bark: f32) -> f32 {
    // Approximate inverse
    600.0 * (bark / 6.0).sinh()
}
