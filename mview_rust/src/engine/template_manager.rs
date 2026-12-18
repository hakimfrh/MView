//! Template Manager & Modular 128x64 OLED Widget Renderer
//! 100% compatible with mview_python/templates.json schema.

use serde::{Deserialize, Serialize};

use crate::core::audio_engine::AudioSnapshot;
use crate::core::hardware_monitor::HardwareSnapshot;
use crate::core::media_controller::MediaState;
use crate::core::settings::templates_path;
use crate::engine::canvas::{OledCanvas, OLED_H, OLED_W};

const EMBEDDED_TEMPLATES: &str = include_str!("../../assets/templates.json");

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TemplateFile {
    #[serde(default)]
    pub current_index: usize,
    #[serde(default)]
    pub templates: Vec<TemplateDef>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct TemplateDef {
    pub name: String,
    #[serde(default = "default_true")]
    pub cycle_active: bool,
    #[serde(default)]
    pub widgets: Vec<WidgetDef>,
}

fn default_true() -> bool {
    true
}
fn default_font_size() -> i32 {
    8
}
fn default_align() -> String {
    "left".to_string()
}
fn default_valign() -> String {
    "center".to_string()
}
fn default_marquee_speed() -> i32 {
    2
}
fn default_source() -> String {
    "output".to_string()
}
fn default_style() -> String {
    "analog_needle".to_string()
}
fn default_bands() -> usize {
    16
}
fn default_metric() -> String {
    "cpu".to_string()
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WidgetDef {
    #[serde(rename = "type")]
    pub widget_type: String,
    #[serde(default)]
    pub name: String,
    #[serde(default)]
    pub x: i32,
    #[serde(default)]
    pub y: i32,
    #[serde(default = "default_w")]
    pub w: i32,
    #[serde(default = "default_h")]
    pub h: i32,
    #[serde(default = "default_true")]
    pub visible: bool,
    #[serde(default)]
    pub z_index: i32,

    // TextWidget
    #[serde(default)]
    pub template: String,
    #[serde(default = "default_font_size")]
    pub font_size: i32,
    #[serde(default)]
    pub font_family: String,
    #[serde(default = "default_align")]
    pub align: String,
    #[serde(default = "default_valign")]
    pub valign: String,
    #[serde(default)]
    pub line_spacing: i32,
    #[serde(default)]
    pub marquee: bool,
    #[serde(default = "default_marquee_speed")]
    pub marquee_speed: i32,
    #[serde(default)]
    pub inverted: bool,

    // VUMeterWidget
    #[serde(default = "default_source")]
    pub source: String,
    #[serde(default = "default_style")]
    pub style: String,
    #[serde(default = "default_true")]
    pub show_labels: bool,
    #[serde(default = "default_true")]
    pub peak_hold: bool,

    // SpectrumWidget
    #[serde(default = "default_bands")]
    pub num_bands: usize,
    #[serde(default)]
    pub bar_gap: i32,

    // ProgressBar / Graph / Battery
    #[serde(default = "default_metric")]
    pub metric: String,
    #[serde(default)]
    pub orientation: String,
    #[serde(default)]
    pub show_border: bool,

    // IconWidget
    #[serde(default)]
    pub icon_name: String,

    // ShapeWidget
    #[serde(default)]
    pub shape_type: String,
}

fn default_w() -> i32 {
    32
}
fn default_h() -> i32 {
    12
}

pub struct RenderContext<'a> {
    pub hw: &'a HardwareSnapshot,
    pub audio: &'a AudioSnapshot,
    pub media: &'a MediaState,
    pub mirror_frame: Option<&'a [bool; OLED_W * OLED_H]>,
    pub tick: u64,
}

impl TemplateFile {
    pub fn load() -> Self {
        let path = templates_path();
        if let Ok(content) = std::fs::read_to_string(&path) {
            if let Ok(parsed) = serde_json::from_str::<TemplateFile>(&content) {
                if !parsed.templates.is_empty() {
                    return parsed;
                }
            }
        }
        serde_json::from_str::<TemplateFile>(EMBEDDED_TEMPLATES).unwrap_or(TemplateFile {
            current_index: 0,
            templates: Vec::new(),
        })
    }

    pub fn save(&self) {
        let path = templates_path();
        if let Ok(json) = serde_json::to_string_pretty(self) {
            let _ = std::fs::write(path, json);
        }
    }

    pub fn active_template(&self) -> Option<&TemplateDef> {
        if self.templates.is_empty() {
            return None;
        }
        let idx = self.current_index.min(self.templates.len() - 1);
        Some(&self.templates[idx])
    }

    pub fn next_cycle_template(&mut self) -> usize {
        if self.templates.is_empty() {
            return 0;
        }
        let n = self.templates.len();
        for step in 1..=n {
            let cand = (self.current_index + step) % n;
            if self.templates[cand].cycle_active {
                self.current_index = cand;
                return cand;
            }
        }
        self.current_index = (self.current_index + 1) % n;
        self.current_index
    }

    pub fn prev_cycle_template(&mut self) -> usize {
        if self.templates.is_empty() {
            return 0;
        }
        let n = self.templates.len();
        for step in 1..=n {
            let cand = (self.current_index + n - step) % n;
            if self.templates[cand].cycle_active {
                self.current_index = cand;
                return cand;
            }
        }
        self.current_index = (self.current_index + n - 1) % n;
        self.current_index
    }

    pub fn render_active(&self, canvas: &mut OledCanvas, ctx: &RenderContext) {
        canvas.clear();
        if let Some(tmpl) = self.active_template() {
            let mut sorted: Vec<&WidgetDef> = tmpl.widgets.iter().filter(|w| w.visible).collect();
            sorted.sort_by_key(|w| w.z_index);
            for w in sorted {
                render_widget(w, canvas, ctx);
            }
        }
    }
}

fn interpolate_text(tmpl: &str, ctx: &RenderContext) -> String {
    let hw = ctx.hw;
    let m = ctx.media;
    let a = ctx.audio;
    tmpl.replace("{cpu}", &format!("{:.0}", hw.cpu_percent))
        .replace("{cpu_freq}", &format!("{}", hw.cpu_freq_mhz))
        .replace("{ram}", &format!("{:.0}", hw.ram_percent))
        .replace("{ram_used_gb}", &format!("{:.1}", hw.ram_used_gb))
        .replace("{ram_total_gb}", &format!("{:.1}", hw.ram_total_gb))
        .replace("{gpu}", &format!("{:.0}", hw.gpu_percent))
        .replace("{disk}", &format!("{:.0}", hw.disk_percent))
        .replace("{net_down}", &hw.net_down_str)
        .replace("{net_up}", &hw.net_up_str)
        .replace("{ping}", &format!("{}", hw.ping_ms))
        .replace("{uptime}", &hw.uptime_str)
        .replace("{media_title}", &m.title)
        .replace("{media_artist}", &m.artist)
        .replace("{media_status}", &m.status)
        .replace("{vol}", &format!("{}", m.master_volume))
        .replace("{out_peak}", &format!("{:.0}%", a.out_peak * 100.0))
        .replace("{mic_peak}", &format!("{:.0}%", a.mic_peak * 100.0))
        .replace("{time}", &hw.time_str)
        .replace("{time_hm}", &hw.time_hm_str)
        .replace("{date}", &hw.date_str)
        .replace("{day}", &hw.day_str)
        .replace("{bat_pc}", &format!("{}", hw.bat_pc_percent))
        .replace("{bat_esp}", &format!("{}", hw.bat_esp_percent))
}

fn get_metric_value(metric: &str, ctx: &RenderContext) -> f32 {
    match metric {
        "cpu" => ctx.hw.cpu_percent / 100.0,
        "ram" => ctx.hw.ram_percent / 100.0,
        "gpu" => ctx.hw.gpu_percent / 100.0,
        "disk" => ctx.hw.disk_percent / 100.0,
        "vol" | "volume" => ctx.media.master_volume as f32 / 100.0,
        "media_progress" => ctx.media.progress_pct / 100.0,
        "bat_pc" => ctx.hw.bat_pc_percent as f32 / 100.0,
        "bat_esp" => ctx.hw.bat_esp_percent as f32 / 100.0,
        "out_vu" | "output" => ctx.audio.out_vu,
        "mic_vu" | "mic" => ctx.audio.mic_vu,
        _ => 0.0,
    }
    .clamp(0.0, 1.0)
}

fn render_widget(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    match w.widget_type.as_str() {
        "text" => render_text(w, canvas, ctx),
        "vu_meter" => render_vu_meter(w, canvas, ctx),
        "spectrum" => render_spectrum(w, canvas, ctx),
        "progress_bar" => render_progress_bar(w, canvas, ctx),
        "graph" => render_graph(w, canvas, ctx),
        "battery" => render_battery(w, canvas, ctx),
        "icon" => canvas.draw_icon(&w.icon_name, w.x, w.y),
        "shape" => render_shape(w, canvas),
        "screen_mirror" => render_screen_mirror(w, canvas, ctx),
        _ => {}
    }
}

fn render_text(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    let text = interpolate_text(&w.template, ctx);
    let scale = if w.font_size >= 16 {
        2
    } else {
        1
    };
    let text_w = OledCanvas::measure_text_width(&text, scale);
    let text_h = 7 * scale;

    if w.inverted {
        canvas.fill_rect(w.x, w.y, w.w, w.h, true);
    }

    let draw_on = !w.inverted;
    let draw_y = match w.valign.as_str() {
        "top" => w.y,
        "bottom" => w.y + (w.h - text_h).max(0),
        _ => w.y + (w.h - text_h).max(0) / 2,
    };

    if w.marquee && text_w > w.w && w.w > 0 {
        let gap = 18;
        let cycle = text_w + gap;
        let offset = ((ctx.tick as i32 * w.marquee_speed.max(1)) % cycle) as i32;
        // Render clipped inside [w.x, w.x + w.w)
        let mut tmp = OledCanvas::new();
        tmp.draw_text(&text, w.x - offset, draw_y, scale, true);
        tmp.draw_text(&text, w.x - offset + cycle, draw_y, scale, true);
        for py in w.y.max(0)..(w.y + w.h).min(OLED_H as i32) {
            for px in w.x.max(0)..(w.x + w.w).min(OLED_W as i32) {
                if tmp.get_pixel(px, py) {
                    canvas.set_pixel(px, py, draw_on);
                }
            }
        }
    } else {
        let draw_x = match w.align.as_str() {
            "center" => w.x + (w.w - text_w) / 2,
            "right" => w.x + (w.w - text_w),
            _ => w.x,
        };
        canvas.draw_text(&text, draw_x, draw_y, scale, draw_on);
    }
}

fn render_vu_meter(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    let (val, peak) = if w.source == "mic" {
        (ctx.audio.mic_vu, ctx.audio.mic_peak)
    } else {
        (ctx.audio.out_vu, ctx.audio.out_peak)
    };

    match w.style.as_str() {
        "analog_needle" => {
            canvas.draw_rect(w.x, w.y, w.w, w.h, true);
            let cx = w.x + w.w / 2;
            let cy = w.y + w.h - 4;
            let radius = (w.w / 2 - 4).min(w.h - 10).max(8) as f32;

            // Draw scale arc ticks (-60 deg to +60 deg)
            for step in 0..=8 {
                let frac = step as f32 / 8.0;
                let angle = (-60.0 + frac * 120.0 - 90.0).to_radians();
                let x0 = cx + (angle.cos() * (radius - 2.0)).round() as i32;
                let y0 = cy + (angle.sin() * (radius - 2.0)).round() as i32;
                let x1 = cx + (angle.cos() * radius).round() as i32;
                let y1 = cy + (angle.sin() * radius).round() as i32;
                canvas.draw_line(x0, y0, x1, y1, true);
            }

            // Needle
            let needle_angle = (-60.0 + val.clamp(0.0, 1.0) * 120.0 - 90.0).to_radians();
            let nx = cx + (needle_angle.cos() * (radius - 3.0)).round() as i32;
            let ny = cy + (needle_angle.sin() * (radius - 3.0)).round() as i32;
            canvas.draw_line(cx, cy, nx, ny, true);
            canvas.fill_rect(cx - 1, cy - 1, 3, 3, true);

            if w.peak_hold {
                let pa = (-60.0 + peak.clamp(0.0, 1.0) * 120.0 - 90.0).to_radians();
                let px = cx + (pa.cos() * radius).round() as i32;
                let py = cy + (pa.sin() * radius).round() as i32;
                canvas.fill_rect(px - 1, py - 1, 2, 2, true);
            }

            if w.show_labels {
                let lbl = if w.source == "mic" { "MIC" } else { "OUT" };
                canvas.draw_text(lbl, w.x + 3, w.y + 2, 1, true);
            }
        }
        "segmented_led" => {
            let segs = (w.w / 4).max(4);
            let active = (val * segs as f32).round() as i32;
            let peak_seg = (peak * segs as f32).round() as i32;
            for i in 0..segs {
                let sx = w.x + i * 4;
                if i < active {
                    canvas.fill_rect(sx, w.y + 1, 3, w.h - 2, true);
                } else {
                    canvas.draw_rect(sx, w.y + 1, 3, w.h - 2, false);
                }
                if w.peak_hold && i == peak_seg - 1 {
                    canvas.fill_rect(sx, w.y, 3, w.h, true);
                }
            }
        }
        _ => {
            canvas.draw_rect(w.x, w.y, w.w, w.h, true);
            let fill_w = ((w.w - 4) as f32 * val).round() as i32;
            if fill_w > 0 {
                canvas.fill_rect(w.x + 2, w.y + 2, fill_w, w.h - 4, true);
            }
        }
    }
}

fn render_spectrum(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    let bands = w.num_bands.clamp(4, 64);
    let gap = if w.w < (bands as i32 * 2 - 1) {
        0
    } else {
        w.bar_gap.max(1)
    };
    let bar_w = ((w.w - (bands as i32 - 1) * gap) / bands as i32).max(1);
    let src_len = ctx.audio.spectrum.len().max(1);

    for i in 0..bands {
        let src_idx = (i * src_len) / bands;
        let val = ctx.audio.spectrum[src_idx].clamp(0.0, 1.0);
        let peak = ctx.audio.spectrum_peaks[src_idx].clamp(0.0, 1.0);

        let bar_h = (val * w.h as f32).round() as i32;
        let bx = w.x + i as i32 * (bar_w + gap);
        let by = w.y + w.h - bar_h;
        if bar_h > 0 {
            canvas.fill_rect(bx, by, bar_w, bar_h, true);
        }
        if w.peak_hold {
            let py = w.y + w.h - (peak * w.h as f32).round() as i32 - 1;
            canvas.fill_rect(bx, py.clamp(w.y, w.y + w.h - 1), bar_w, 1, true);
        }
    }
}

fn render_progress_bar(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    let val = get_metric_value(&w.metric, ctx);
    canvas.draw_rect(w.x, w.y, w.w, w.h, true);
    if w.orientation == "vertical" {
        let fh = ((w.h - 4).max(0) as f32 * val).round() as i32;
        if fh > 0 {
            canvas.fill_rect(w.x + 2, w.y + w.h - 2 - fh, (w.w - 4).max(1), fh, true);
        }
    } else {
        let fw = ((w.w - 4).max(0) as f32 * val).round() as i32;
        if fw > 0 {
            canvas.fill_rect(w.x + 2, w.y + 2, fw, (w.h - 4).max(1), true);
        }
    }
}

fn render_graph(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    if w.show_border {
        canvas.draw_rect(w.x, w.y, w.w, w.h, true);
    }
    let hist = match w.metric.as_str() {
        "ram" => &ctx.hw.ram_history,
        "net_down" => &ctx.hw.net_down_history,
        "net_up" => &ctx.hw.net_up_history,
        _ => &ctx.hw.cpu_history,
    };
    if hist.len() < 2 || w.w < 4 || w.h < 4 {
        return;
    }

    let inner_w = (w.w - 2).max(2);
    let inner_h = (w.h - 2).max(2);
    let n = hist.len();
    let mut prev_x = w.x + 1;
    let mut prev_y = w.y + 1 + inner_h - ((hist[0].clamp(0.0, 100.0) / 100.0) * inner_h as f32) as i32;

    for i in 1..inner_w {
        let h_idx = ((i as usize * n) / inner_w as usize).min(n - 1);
        let px = w.x + 1 + i;
        let py = w.y + 1 + inner_h - ((hist[h_idx].clamp(0.0, 100.0) / 100.0) * inner_h as f32) as i32;
        canvas.draw_line(prev_x, prev_y, px, py, true);
        prev_x = px;
        prev_y = py;
    }
}

fn render_battery(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    let (pct, charging) = if w.metric == "bat_esp" {
        (ctx.hw.bat_esp_percent, false)
    } else {
        (ctx.hw.bat_pc_percent, ctx.hw.bat_pc_charging)
    };
    let bw = (w.w - 3).max(8);
    let bh = w.h.max(6);
    canvas.draw_rect(w.x, w.y, bw, bh, true);
    canvas.fill_rect(w.x + bw, w.y + 2, 2, (bh - 4).max(2), true);
    let fill_w = (((bw - 4) as f32) * (pct as f32 / 100.0)).round() as i32;
    if fill_w > 0 {
        canvas.fill_rect(w.x + 2, w.y + 2, fill_w, (bh - 4).max(2), true);
    }
    if charging {
        canvas.draw_icon("bolt_8", w.x + bw + 3, w.y);
    }
}

fn render_shape(w: &WidgetDef, canvas: &mut OledCanvas) {
    match w.shape_type.as_str() {
        "line_h" => canvas.fill_rect(w.x, w.y, w.w, w.h.max(1), true),
        "line_v" => canvas.fill_rect(w.x, w.y, w.w.max(1), w.h, true),
        "rect_fill" => canvas.fill_rect(w.x, w.y, w.w, w.h, true),
        "rect_invert" => canvas.invert_rect(w.x, w.y, w.w, w.h),
        _ => canvas.draw_rect(w.x, w.y, w.w, w.h, true),
    }
}

fn render_screen_mirror(w: &WidgetDef, canvas: &mut OledCanvas, ctx: &RenderContext) {
    if let Some(frame) = ctx.mirror_frame {
        for py in 0..w.h.min(OLED_H as i32 - w.y).max(0) {
            for px in 0..w.w.min(OLED_W as i32 - w.x).max(0) {
                let gx = (w.x + px) as usize;
                let gy = (w.y + py) as usize;
                if gx < OLED_W && gy < OLED_H {
                    canvas.set_pixel(gx as i32, gy as i32, frame[gy * OLED_W + gx]);
                }
            }
        }
    } else {
        canvas.draw_rect(w.x, w.y, w.w, w.h, true);
        canvas.draw_text("SCREEN MIRROR", w.x + 12, w.y + w.h / 2 - 4, 1, true);
    }
}
