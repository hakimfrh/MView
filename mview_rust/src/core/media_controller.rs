//! Windows Media Controller (SMTC + Master Volume)
//! Reads Now Playing metadata (Title, Artist, Status, Progress) via WinRT SMTC
//! and controls Windows Master Volume via WASAPI IAudioEndpointVolume.

use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread;
use std::time::Duration;

use crossbeam_channel::{unbounded, Sender};
use parking_lot::RwLock;
use windows::Media::Control::{
    GlobalSystemMediaTransportControlsSessionManager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus,
};
use windows::Win32::Media::Audio::Endpoints::IAudioEndpointVolume;
use windows::Win32::Media::Audio::{eMultimedia, eRender, IMMDeviceEnumerator, MMDeviceEnumerator};
use windows::Win32::System::Com::{
    CoCreateInstance, CoInitializeEx, CoUninitialize, CLSCTX_ALL, COINIT_MULTITHREADED,
};
use windows::Win32::UI::Input::KeyboardAndMouse::{
    SendInput, INPUT, INPUT_0, INPUT_KEYBOARD, KEYBDINPUT, KEYEVENTF_KEYUP, VIRTUAL_KEY,
    VK_MEDIA_NEXT_TRACK, VK_MEDIA_PLAY_PAUSE, VK_MEDIA_PREV_TRACK,
};

#[derive(Debug, Clone)]
pub struct MediaState {
    pub title: String,
    pub artist: String,
    pub status: String, // "PLAY" | "PAUSE" | "STOP"
    pub progress_pct: f32,
    pub elapsed_str: String,
    pub duration_str: String,
    pub master_volume: u8,
}

impl Default for MediaState {
    fn default() -> Self {
        Self {
            title: "No Media".to_string(),
            artist: "Idle".to_string(),
            status: "STOP".to_string(),
            progress_pct: 0.0,
            elapsed_str: "0:00".to_string(),
            duration_str: "0:00".to_string(),
            master_volume: 50,
        }
    }
}

enum MediaCmd {
    PlayPause,
    Next,
    Prev,
    SetVolume(u8),
    VolUp,
    VolDown,
}

pub struct MediaController {
    state: Arc<RwLock<MediaState>>,
    cmd_tx: Sender<MediaCmd>,
    running: Arc<AtomicBool>,
}

impl MediaController {
    pub fn start() -> Self {
        let state = Arc::new(RwLock::new(MediaState::default()));
        let (cmd_tx, cmd_rx) = unbounded::<MediaCmd>();
        let running = Arc::new(AtomicBool::new(true));

        let st = state.clone();
        let run = running.clone();

        thread::spawn(move || unsafe {
            let _ = CoInitializeEx(None, COINIT_MULTITHREADED);

            // Try to get SMTC SessionManager
            let manager = GlobalSystemMediaTransportControlsSessionManager::RequestAsync()
                .ok()
                .and_then(|op| op.get().ok());

            // Try to get Master Volume COM interface
            let ep_vol: Option<IAudioEndpointVolume> = CoCreateInstance::<_, IMMDeviceEnumerator>(
                &MMDeviceEnumerator,
                None,
                CLSCTX_ALL,
            )
            .ok()
            .and_then(|enm| enm.GetDefaultAudioEndpoint(eRender, eMultimedia).ok())
            .and_then(|dev| dev.Activate::<IAudioEndpointVolume>(CLSCTX_ALL, None).ok());

            while run.load(Ordering::Relaxed) {
                // Process pending commands
                while let Ok(cmd) = cmd_rx.try_recv() {
                    match cmd {
                        MediaCmd::PlayPause => {
                            let mut handled = false;
                            if let Some(mgr) = &manager {
                                if let Ok(sess) = mgr.GetCurrentSession() {
                                    if let Ok(op) = sess.TryTogglePlayPauseAsync() {
                                        let _ = op.get();
                                        handled = true;
                                    }
                                }
                            }
                            if !handled {
                                send_media_key(VK_MEDIA_PLAY_PAUSE);
                            }
                        }
                        MediaCmd::Next => {
                            let mut handled = false;
                            if let Some(mgr) = &manager {
                                if let Ok(sess) = mgr.GetCurrentSession() {
                                    if let Ok(op) = sess.TrySkipNextAsync() {
                                        let _ = op.get();
                                        handled = true;
                                    }
                                }
                            }
                            if !handled {
                                send_media_key(VK_MEDIA_NEXT_TRACK);
                            }
                        }
                        MediaCmd::Prev => {
                            let mut handled = false;
                            if let Some(mgr) = &manager {
                                if let Ok(sess) = mgr.GetCurrentSession() {
                                    if let Ok(op) = sess.TrySkipPreviousAsync() {
                                        let _ = op.get();
                                        handled = true;
                                    }
                                }
                            }
                            if !handled {
                                send_media_key(VK_MEDIA_PREV_TRACK);
                            }
                        }
                        MediaCmd::SetVolume(pct) => {
                            if let Some(vol) = &ep_vol {
                                let scalar = (pct.min(100) as f32) / 100.0;
                                let _ = vol.SetMasterVolumeLevelScalar(scalar, std::ptr::null());
                            }
                        }
                        MediaCmd::VolUp => {
                            if let Some(vol) = &ep_vol {
                                if let Ok(cur) = vol.GetMasterVolumeLevelScalar() {
                                    let _ = vol.SetMasterVolumeLevelScalar(
                                        (cur + 0.05).min(1.0),
                                        std::ptr::null(),
                                    );
                                }
                            }
                        }
                        MediaCmd::VolDown => {
                            if let Some(vol) = &ep_vol {
                                if let Ok(cur) = vol.GetMasterVolumeLevelScalar() {
                                    let _ = vol.SetMasterVolumeLevelScalar(
                                        (cur - 0.05).max(0.0),
                                        std::ptr::null(),
                                    );
                                }
                            }
                        }
                    }
                }

                // Poll SMTC & Volume
                let mut new_state = MediaState::default();
                if let Some(vol) = &ep_vol {
                    if let Ok(scalar) = vol.GetMasterVolumeLevelScalar() {
                        new_state.master_volume = (scalar * 100.0).round().clamp(0.0, 100.0) as u8;
                    }
                }

                if let Some(mgr) = &manager {
                    if let Ok(sess) = mgr.GetCurrentSession() {
                        if let Ok(op) = sess.TryGetMediaPropertiesAsync() {
                            if let Ok(props) = op.get() {
                                let title = props.Title().map(|s| s.to_string()).unwrap_or_default();
                                let artist = props.Artist().map(|s| s.to_string()).unwrap_or_default();
                                if !title.is_empty() {
                                    new_state.title = title;
                                }
                                if !artist.is_empty() {
                                    new_state.artist = artist;
                                }
                            }
                        }
                        if let Ok(pb) = sess.GetPlaybackInfo() {
                            if let Ok(ps) = pb.PlaybackStatus() {
                                new_state.status = match ps {
                                    GlobalSystemMediaTransportControlsSessionPlaybackStatus::Playing => "PLAY".to_string(),
                                    GlobalSystemMediaTransportControlsSessionPlaybackStatus::Paused => "PAUSE".to_string(),
                                    _ => "STOP".to_string(),
                                };
                            }
                        }
                        if let Ok(tl) = sess.GetTimelineProperties() {
                            if let (Ok(pos), Ok(end)) = (tl.Position(), tl.EndTime()) {
                                let pos_s = (pos.Duration / 10_000_000).max(0);
                                let end_s = (end.Duration / 10_000_000).max(0);
                                if end_s > 0 {
                                    new_state.progress_pct =
                                        ((pos_s as f32 / end_s as f32) * 100.0).clamp(0.0, 100.0);
                                }
                                new_state.elapsed_str = format_mmss(pos_s);
                                new_state.duration_str = format_mmss(end_s);
                            }
                        }
                    }
                }

                *st.write() = new_state;
                thread::sleep(Duration::from_millis(450));
            }

            CoUninitialize();
        });

        Self {
            state,
            cmd_tx,
            running,
        }
    }

    pub fn state(&self) -> MediaState {
        self.state.read().clone()
    }

    pub fn play_pause(&self) {
        let _ = self.cmd_tx.send(MediaCmd::PlayPause);
    }

    pub fn next(&self) {
        let _ = self.cmd_tx.send(MediaCmd::Next);
    }

    pub fn prev(&self) {
        let _ = self.cmd_tx.send(MediaCmd::Prev);
    }

    pub fn set_volume(&self, pct: u8) {
        let _ = self.cmd_tx.send(MediaCmd::SetVolume(pct));
    }

    pub fn vol_up(&self) {
        let _ = self.cmd_tx.send(MediaCmd::VolUp);
    }

    pub fn vol_down(&self) {
        let _ = self.cmd_tx.send(MediaCmd::VolDown);
    }
}

impl Drop for MediaController {
    fn drop(&mut self) {
        self.running.store(false, Ordering::SeqCst);
    }
}

fn format_mmss(secs: i64) -> String {
    let m = secs / 60;
    let s = secs % 60;
    format!("{}:{:02}", m, s)
}

unsafe fn send_media_key(vk: VIRTUAL_KEY) {
    let inputs = [
        INPUT {
            r#type: INPUT_KEYBOARD,
            Anonymous: INPUT_0 {
                ki: KEYBDINPUT {
                    wVk: vk,
                    ..Default::default()
                },
            },
        },
        INPUT {
            r#type: INPUT_KEYBOARD,
            Anonymous: INPUT_0 {
                ki: KEYBDINPUT {
                    wVk: vk,
                    dwFlags: KEYEVENTF_KEYUP,
                    ..Default::default()
                },
            },
        },
    ];
    let _ = SendInput(&inputs, std::mem::size_of::<INPUT>() as i32);
}
