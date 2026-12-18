use serde::{Deserialize, Serialize};
use std::path::PathBuf;

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct AppSettings {
    pub theme_mode: String,
    pub oled_glow: String,
    pub hardware_contrast: u8,
    pub selected_port: String,
    pub selected_bt_mac: String,
    pub connection_mode: String, // "bluetooth" | "serial" | "auto"
    pub baud_rate: u32,
    pub target_fps: u32,
    pub audio_mic_device: Option<String>,
    pub audio_output_device: Option<serde_json::Value>,
    pub audio_spec_source: String,
    pub spectrum_algorithm: String,
    pub treble_boost: f32,
    pub spectrum_dynamic_range: f32,
    pub output_gain: f32,
    pub mic_gain: f32,
    pub decay_speed: f32,
    #[serde(default = "default_true")]
    pub auto_gain_output: bool,
    #[serde(default = "default_true")]
    pub auto_gain_mic: bool,
    pub active_nav: String,
    pub current_template_index: usize,
    pub floating_scale: f32,
    pub minimize_to_tray: bool,
    pub compression_enabled: bool,
}

impl Default for AppSettings {
    fn default() -> Self {
        Self {
            theme_mode: "dark".to_string(),
            oled_glow: "Cyan".to_string(),
            hardware_contrast: 200,
            selected_port: String::new(),
            selected_bt_mac: String::new(),
            connection_mode: "auto".to_string(),
            baud_rate: 115200,
            target_fps: 30,
            audio_mic_device: None,
            audio_output_device: None,
            audio_spec_source: "output".to_string(),
            spectrum_algorithm: "pink_noise".to_string(),
            treble_boost: 0.75,
            spectrum_dynamic_range: 36.0,
            output_gain: 1.0,
            mic_gain: 1.8,
            decay_speed: 0.18,
            auto_gain_output: true,
            auto_gain_mic: true,
            active_nav: "Dashboard".to_string(),
            current_template_index: 0,
            floating_scale: 3.0,
            minimize_to_tray: true,
            compression_enabled: true,
        }
    }
}

pub fn app_data_dir() -> PathBuf {
    if let Ok(exe) = std::env::current_exe() {
        if let Some(dir) = exe.parent() {
            // If running from target/release or target/debug, prefer workspace/cwd if templates.json exists there
            let cwd = std::env::current_dir().unwrap_or_else(|_| dir.to_path_buf());
            if cwd.join("assets").join("templates.json").exists() || cwd.join("templates.json").exists() {
                return cwd;
            }
            return dir.to_path_buf();
        }
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("."))
}

pub fn settings_path() -> PathBuf {
    let base = app_data_dir();
    if base.join("settings.json").exists() {
        base.join("settings.json")
    } else if base.join("assets").join("settings.json").exists() {
        base.join("assets").join("settings.json")
    } else {
        base.join("settings.json")
    }
}

pub fn templates_path() -> PathBuf {
    let base = app_data_dir();
    if base.join("templates.json").exists() {
        base.join("templates.json")
    } else if base.join("assets").join("templates.json").exists() {
        base.join("assets").join("templates.json")
    } else {
        base.join("templates.json")
    }
}

fn default_true() -> bool {
    true
}

impl AppSettings {
    pub fn load() -> Self {
        let path = settings_path();
        if let Ok(content) = std::fs::read_to_string(&path) {
            if let Ok(parsed) = serde_json::from_str::<AppSettings>(&content) {
                return parsed;
            }
        }
        Self::default()
    }

    pub fn save(&self) {
        let path = app_data_dir().join("settings.json");
        if let Ok(json) = serde_json::to_string_pretty(self) {
            let _ = std::fs::write(path, json);
        }
    }
}
