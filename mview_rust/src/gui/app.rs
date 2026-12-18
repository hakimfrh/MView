//! MView Studio Main Application — Windows 11 Fluent Dark UI

use std::sync::atomic::{AtomicBool, AtomicU32, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};

use eframe::egui;
use egui::{
    Color32, CornerRadius, Frame, Margin, Pos2, Rect, RichText, Sense, Stroke, TextureHandle,
    TextureOptions, Vec2, ViewportBuilder, ViewportId,
};
use parking_lot::RwLock;

use crate::core::audio_engine::{AudioConfig, AudioDeviceInfo, AudioEngine};
use crate::core::device_comm::{BtDeviceInfo, CommState, ConnectTarget, DeviceComm, SerialPortInfo};
use crate::core::hardware_monitor::HardwareMonitor;
use crate::core::media_controller::MediaController;
use crate::core::protocol::{build_response, Esp32Event};
use crate::core::screen_mirror::{capture_oled_frame, list_visible_windows, MirrorMode, WindowInfo};
use crate::core::settings::AppSettings;
use crate::engine::canvas::{OledCanvas, OledGlow, OLED_H, OLED_W};
use crate::engine::icons::ALL_ICONS;
use crate::engine::template_manager::{RenderContext, TemplateDef, TemplateFile, WidgetDef};
use crate::gui::theme::{
    apply_fluent_dark, draw_fft_visualizer, draw_vu_bar, fluent_card, kpi_card, ACCENT_BLUE,
    ACCENT_BLUE_DIM, BG_CARD_ALT, BG_SIDEBAR, BORDER_SUBTLE, STATUS_AMBER, STATUS_GREEN,
    STATUS_RED, TEXT_PRIMARY, TEXT_SECONDARY,
};
use crate::gui::tray::{SystemTray, TrayAction};

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum NavTab {
    Dashboard,
    Connection,
    Audio,
    Studio,
    ScreenMirror,
    Settings,
}

pub struct MViewApp {
    settings: AppSettings,
    templates: Arc<RwLock<TemplateFile>>,
    latest_canvas: Arc<RwLock<OledCanvas>>,
    oled_tex: Option<TextureHandle>,

    comm: Arc<DeviceComm>,
    hw: Arc<HardwareMonitor>,
    audio: Arc<AudioEngine>,
    media: Arc<MediaController>,
    tray: Option<SystemTray>,
    mirror_cfg: Arc<RwLock<(MirrorMode, bool)>>,
    target_fps_shared: Arc<AtomicU32>,
    bg_running: Arc<AtomicBool>,

    bt_devices: Vec<BtDeviceInfo>,
    serial_ports: Vec<SerialPortInfo>,
    audio_out_devs: Vec<AudioDeviceInfo>,
    audio_in_devs: Vec<AudioDeviceInfo>,
    windows_list: Vec<WindowInfo>,

    selected_bt_idx: Option<usize>,
    selected_com_idx: Option<usize>,
    active_tab: NavTab,

    // Studio WYSIWYG state
    selected_widget_idx: Option<usize>,
    drag_accum: Vec2,
    json_import_buf: String,
    studio_status: String,

    // Screen mirror state
    mirror_mode: MirrorMode,
    mirror_dither: bool,
    mirror_area_x: i32,
    mirror_area_y: i32,
    mirror_area_w: i32,
    mirror_area_h: i32,

    show_floating_hud: bool,
    window_visible: bool,
    allow_exit: bool,
}

impl MViewApp {
    pub fn new(cc: &eframe::CreationContext<'_>, start_floating: bool) -> Self {
        apply_fluent_dark(&cc.egui_ctx);

        let settings = AppSettings::load();
        let mut templates = TemplateFile::load();
        if settings.current_template_index < templates.templates.len() {
            templates.current_index = settings.current_template_index;
        }

        let audio_cfg = AudioConfig {
            output_gain: settings.output_gain,
            mic_gain: settings.mic_gain,
            treble_boost: settings.treble_boost,
            dynamic_range: settings.spectrum_dynamic_range,
            decay_speed: settings.decay_speed,
            spec_source: settings.audio_spec_source.clone(),
            algorithm: settings.spectrum_algorithm.clone(),
            auto_gain_output: settings.auto_gain_output,
            auto_gain_mic: settings.auto_gain_mic,
        };

        let comm = Arc::new(DeviceComm::new(settings.target_fps));
        comm.set_compression(settings.compression_enabled);
        let hw = Arc::new(HardwareMonitor::start());
        let audio = Arc::new(AudioEngine::start(audio_cfg));
        let media = Arc::new(MediaController::start());
        let templates = Arc::new(RwLock::new(templates));
        let latest_canvas = Arc::new(RwLock::new(OledCanvas::new()));
        let mirror_cfg = Arc::new(RwLock::new((MirrorMode::EntireScreen, true)));
        let target_fps_shared = Arc::new(AtomicU32::new(settings.target_fps.clamp(5, 60)));
        let bg_running = Arc::new(AtomicBool::new(true));

        // Dedicated background thread for OLED rendering, Screen Mirror, ESP32 events & streaming
        {
            let t_templates = templates.clone();
            let t_comm = comm.clone();
            let t_hw = hw.clone();
            let t_audio = audio.clone();
            let t_media = media.clone();
            let t_canvas = latest_canvas.clone();
            let t_mirror = mirror_cfg.clone();
            let t_fps = target_fps_shared.clone();
            let t_run = bg_running.clone();

            std::thread::spawn(move || {
                let mut local_canvas = OledCanvas::new();
                let mut tick: u64 = 0;
                let mut last_mirror_frame: Option<[bool; OLED_W * OLED_H]> = None;
                let mut last_mirror_time = Instant::now() - Duration::from_secs(1);

                while t_run.load(Ordering::Relaxed) {
                    let loop_start = Instant::now();
                    tick = tick.wrapping_add(1);

                    // 1. Handle ESP32 incoming events
                    while let Some(ev) = t_comm.try_recv_event() {
                        match ev {
                            Esp32Event::Ping => {
                                t_comm.send_command_bytes(build_response("PING", None));
                            }
                            Esp32Event::Battery(pct) => {
                                t_hw.set_esp_battery(pct);
                                t_comm.send_command_bytes(build_response(
                                    "BATTERY",
                                    Some(&pct.to_string()),
                                ));
                            }
                            Esp32Event::Command(cmd) => {
                                match cmd.as_str() {
                                    "NEXT" => t_media.next(),
                                    "PREV" => t_media.prev(),
                                    "PLAYPAUSE" => t_media.play_pause(),
                                    "VOL_UP" => t_media.vol_up(),
                                    "VOL_DOWN" => t_media.vol_down(),
                                    "TEMPLATE_NEXT" => {
                                        t_templates.write().next_cycle_template();
                                    }
                                    "TEMPLATE_PREV" => {
                                        t_templates.write().prev_cycle_template();
                                    }
                                    _ => {}
                                }
                                t_comm.send_command_bytes(build_response(&cmd, None));
                            }
                            _ => {}
                        }
                    }

                    // 2. Capture screen mirror if active scene uses it
                    let needs_mirror = t_templates
                        .read()
                        .active_template()
                        .map(|t| {
                            t.widgets
                                .iter()
                                .any(|w| w.visible && w.widget_type == "screen_mirror")
                        })
                        .unwrap_or(false);

                    if needs_mirror && last_mirror_time.elapsed() >= Duration::from_millis(33) {
                        let (mode, dither) = t_mirror.read().clone();
                        last_mirror_frame = Some(capture_oled_frame(&mode, dither));
                        last_mirror_time = Instant::now();
                    }

                    // 3. Render active OLED canvas
                    let hw_snap = t_hw.snapshot();
                    let audio_snap = t_audio.snapshot();
                    let media_snap = t_media.state();
                    let rctx = RenderContext {
                        hw: &hw_snap,
                        audio: &audio_snap,
                        media: &media_snap,
                        mirror_frame: last_mirror_frame.as_ref(),
                        tick,
                    };
                    t_templates.read().render_active(&mut local_canvas, &rctx);

                    // 4. Stream 1024-byte frame to ESP32
                    t_comm.send_frame(local_canvas.to_ssd1306_buffer());

                    // 5. Publish canvas for UI preview
                    *t_canvas.write() = local_canvas.clone();

                    let fps = t_fps.load(Ordering::Relaxed).clamp(5, 60);
                    let target_dt = Duration::from_millis((1000 / fps) as u64);
                    let elapsed = loop_start.elapsed();
                    if elapsed < target_dt {
                        std::thread::sleep(target_dt - elapsed);
                    }
                }
            });
        }

        let bt_devices = DeviceComm::list_bluetooth_devices(false);
        let serial_ports = DeviceComm::list_serial_ports();
        let selected_bt_idx = bt_devices
            .iter()
            .position(|d| d.mac_str == settings.selected_bt_mac || d.is_mview);
        let selected_com_idx = serial_ports
            .iter()
            .position(|p| p.port_name == settings.selected_port || p.is_mview);

        let active_tab = match settings.active_nav.as_str() {
            "Connection" => NavTab::Connection,
            "Audio" => NavTab::Audio,
            "Studio" => NavTab::Studio,
            "ScreenMirror" => NavTab::ScreenMirror,
            "Settings" => NavTab::Settings,
            _ => NavTab::Dashboard,
        };

        settings.save();

        Self {
            settings,
            templates,
            latest_canvas,
            oled_tex: None,
            comm,
            hw,
            audio,
            media,
            tray: SystemTray::new(cc.egui_ctx.clone()),
            mirror_cfg,
            target_fps_shared,
            bg_running,
            bt_devices,
            serial_ports,
            audio_out_devs: AudioEngine::list_output_devices(),
            audio_in_devs: AudioEngine::list_input_devices(),
            windows_list: list_visible_windows(),
            selected_bt_idx,
            selected_com_idx,
            active_tab,
            selected_widget_idx: None,
            drag_accum: Vec2::ZERO,
            json_import_buf: String::new(),
            studio_status: String::new(),
            mirror_mode: MirrorMode::EntireScreen,
            mirror_dither: true,
            mirror_area_x: 0,
            mirror_area_y: 0,
            mirror_area_w: 1280,
            mirror_area_h: 720,
            show_floating_hud: start_floating,
            window_visible: !start_floating,
            allow_exit: false,
        }
    }

    fn refresh_devices(&mut self, scan_bt_inquiry: bool) {
        self.bt_devices = DeviceComm::list_bluetooth_devices(scan_bt_inquiry);
        self.serial_ports = DeviceComm::list_serial_ports();
        self.selected_bt_idx = self
            .bt_devices
            .iter()
            .position(|d| d.mac_str == self.settings.selected_bt_mac || d.is_mview);
        self.selected_com_idx = self
            .serial_ports
            .iter()
            .position(|p| p.port_name == self.settings.selected_port || p.is_mview);
    }

    fn quick_auto_connect(&mut self) {
        if let Some(idx) = self.selected_bt_idx {
            if let Some(bt) = self.bt_devices.get(idx).cloned() {
                self.settings.selected_bt_mac = bt.mac_str.clone();
                self.settings.connection_mode = "bluetooth".to_string();
                self.settings.save();
                self.comm.connect(ConnectTarget::BluetoothRfcomm {
                    mac_u64: bt.mac_u64,
                    name: bt.name,
                });
                return;
            }
        }
        if let Some(idx) = self.selected_com_idx {
            if let Some(sp) = self.serial_ports.get(idx).cloned() {
                self.settings.selected_port = sp.port_name.clone();
                self.settings.connection_mode = "serial".to_string();
                self.settings.save();
                self.comm.connect(ConnectTarget::SerialCom {
                    port_name: sp.port_name,
                    baud_rate: self.settings.baud_rate,
                });
            }
        }
    }

    fn handle_tray_actions(&mut self, ctx: &egui::Context) {
        let actions = if let Some(tray) = &self.tray {
            tray.poll_actions()
        } else {
            Vec::new()
        };
        for act in actions {
            match act {
                TrayAction::ShowWindow => {
                    self.window_visible = true;
                    ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
                    ctx.send_viewport_cmd(egui::ViewportCommand::Minimized(false));
                    ctx.send_viewport_cmd(egui::ViewportCommand::Focus);
                }
                TrayAction::NextScene => {
                    let idx = self.templates.write().next_cycle_template();
                    self.settings.current_template_index = idx;
                    self.settings.save();
                }
                TrayAction::PrevScene => {
                    let idx = self.templates.write().prev_cycle_template();
                    self.settings.current_template_index = idx;
                    self.settings.save();
                }
                TrayAction::ToggleFloating => {
                    self.show_floating_hud = !self.show_floating_hud;
                }
                TrayAction::Disconnect => {
                    self.comm.disconnect();
                }
                TrayAction::Exit => {
                    self.allow_exit = true;
                    self.bg_running.store(false, Ordering::SeqCst);
                    self.comm.disconnect();
                    self.settings.save();
                    ctx.send_viewport_cmd(egui::ViewportCommand::Visible(true));
                    ctx.send_viewport_cmd(egui::ViewportCommand::Close);
                    std::process::exit(0);
                }
            }
        }
    }

    fn update_oled_texture(&mut self, ctx: &egui::Context) {
        let glow = OledGlow::from_str(&self.settings.oled_glow);
        let img = self.latest_canvas.read().to_color_image(glow);
        match &mut self.oled_tex {
            Some(tex) => tex.set(img, TextureOptions::NEAREST),
            None => {
                self.oled_tex =
                    Some(ctx.load_texture("oled_preview", img, TextureOptions::NEAREST));
            }
        }
    }

    fn draw_floating_hud(&mut self, ctx: &egui::Context) {
        if !self.show_floating_hud {
            return;
        }
        let scale = self.settings.floating_scale.clamp(2.0, 5.0);
        let w = OLED_W as f32 * scale + 12.0;
        let h = OLED_H as f32 * scale + 12.0;

        let vp_id = ViewportId::from_hash_of("mview_floating_hud");
        let builder = ViewportBuilder::default()
            .with_title("MView Mini-OLED")
            .with_inner_size([w, h])
            .with_decorations(false)
            .with_always_on_top()
            .with_resizable(false);

        ctx.show_viewport_immediate(vp_id, builder, |hud_ctx, _class| {
            egui::CentralPanel::default()
                .frame(
                    Frame::NONE
                        .fill(Color32::from_rgb(10, 11, 14))
                        .stroke(Stroke::new(
                            1.5_f32,
                            OledGlow::from_str(&self.settings.oled_glow).color(),
                        ))
                        .corner_radius(CornerRadius::same(6))
                        .inner_margin(6.0),
                )
                .show(hud_ctx, |ui| {
                    let resp = ui.interact(
                        ui.max_rect(),
                        ui.id().with("hud_drag"),
                        Sense::click_and_drag(),
                    );
                    if resp.dragged() {
                        hud_ctx.send_viewport_cmd(egui::ViewportCommand::StartDrag);
                    }
                    if resp.secondary_clicked() {
                        self.show_floating_hud = false;
                    }
                    if let Some(tex) = &self.oled_tex {
                        ui.image((
                            tex.id(),
                            Vec2::new(OLED_W as f32 * scale, OLED_H as f32 * scale),
                        ));
                    }
                });
        });
    }
}

impl eframe::App for MViewApp {
    fn update(&mut self, ctx: &egui::Context, _frame: &mut eframe::Frame) {
        if ctx.input(|i| i.viewport().close_requested())
            && self.settings.minimize_to_tray
            && !self.allow_exit
        {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            ctx.send_viewport_cmd(egui::ViewportCommand::Visible(false));
            self.window_visible = false;
        }

        self.handle_tray_actions(ctx);

        if !self.window_visible && !self.show_floating_hud {
            // Sleep cleanly in Win32 message loop without triggering hidden swap_buffers()
            return;
        }

        self.update_oled_texture(ctx);
        self.draw_floating_hud(ctx);

        ctx.request_repaint_after(Duration::from_millis(
            (1000 / self.settings.target_fps.max(10)) as u64,
        ));

        if !self.window_visible {
            return;
        }

        // Top Fluent Command Bar
        egui::TopBottomPanel::top("fluent_header")
            .frame(
                Frame::NONE
                    .fill(BG_SIDEBAR)
                    .stroke(Stroke::new(1.0, BORDER_SUBTLE))
                    .inner_margin(Margin::symmetric(14, 10)),
            )
            .show(ctx, |ui| {
                ui.horizontal(|ui| {
                    ui.label(
                        RichText::new("MView Studio")
                            .size(16.0)
                            .strong()
                            .color(TEXT_PRIMARY),
                    );
                    Frame::NONE
                        .fill(Color32::from_rgba_unmultiplied(76, 194, 255, 25))
                        .stroke(Stroke::new(1.0, Color32::from_rgba_unmultiplied(76, 194, 255, 80)))
                        .corner_radius(CornerRadius::same(4))
                        .inner_margin(Margin::symmetric(6, 2))
                        .show(ui, |ui| {
                            ui.label(RichText::new("v3.0 Fluent").size(11.0).color(ACCENT_BLUE));
                        });

                    ui.add_space(10.0);

                    let state = self.comm.state();
                    let (dot_col, status_txt) = match state {
                        CommState::Connected => (
                            STATUS_GREEN,
                            format!("Connected · {}", self.comm.active_target()),
                        ),
                        CommState::Connecting => (STATUS_AMBER, "Connecting...".to_string()),
                        CommState::Simulating => (ACCENT_BLUE, "Virtual Simulator".to_string()),
                        CommState::Disconnected => (STATUS_RED, "Disconnected".to_string()),
                    };

                    Frame::NONE
                        .fill(BG_CARD_ALT)
                        .corner_radius(CornerRadius::same(12))
                        .inner_margin(Margin::symmetric(10, 3))
                        .show(ui, |ui| {
                            ui.horizontal(|ui| {
                                let (r, _) = ui.allocate_exact_size(Vec2::splat(8.0), Sense::hover());
                                ui.painter().circle_filled(r.center(), 4.0, dot_col);
                                ui.label(RichText::new(status_txt).size(12.0).color(TEXT_PRIMARY));
                                if state == CommState::Connected || state == CommState::Simulating {
                                    ui.label(
                                        RichText::new(format!(
                                            "· {:.0} FPS · {}B",
                                            self.comm.fps_actual(),
                                            self.comm.last_compressed_size()
                                        ))
                                        .size(11.5)
                                        .color(TEXT_SECONDARY),
                                    );
                                }
                            });
                        });

                    ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                        let hud_btn = egui::Button::new(
                            RichText::new(if self.show_floating_hud {
                                "Hide Mini-HUD"
                            } else {
                                "Floating Mini-HUD"
                            })
                            .size(12.5),
                        );
                        if ui.add(hud_btn).clicked() {
                            self.show_floating_hud = !self.show_floating_hud;
                        }

                        if state == CommState::Disconnected {
                            let conn_btn = egui::Button::new(
                                RichText::new("⚡ Quick Connect").size(12.5).color(Color32::WHITE),
                            )
                            .fill(ACCENT_BLUE_DIM);
                            if ui.add(conn_btn).clicked() {
                                self.quick_auto_connect();
                            }
                        } else if ui.button("Disconnect").clicked() {
                            self.comm.disconnect();
                        }
                    });
                });
            });

        // Left Fluent Navigation Rail
        egui::SidePanel::left("fluent_nav")
            .exact_width(190.0)
            .frame(
                Frame::NONE
                    .fill(BG_SIDEBAR)
                    .stroke(Stroke::new(1.0, BORDER_SUBTLE))
                    .inner_margin(Margin::symmetric(10, 12)),
            )
            .show(ctx, |ui| {
                let navs = [
                    (NavTab::Dashboard, "🏠", "Dashboard"),
                    (NavTab::Connection, "📶", "Connection"),
                    (NavTab::Audio, "🎛", "Audio & FFT"),
                    (NavTab::Studio, "🎨", "Layout Studio"),
                    (NavTab::ScreenMirror, "🖥", "Screen Mirror"),
                    (NavTab::Settings, "⚙", "Settings"),
                ];
                for (tab, icon, label) in navs {
                    let selected = self.active_tab == tab;
                    let fill = if selected {
                        Color32::from_rgb(48, 49, 56)
                    } else {
                        Color32::TRANSPARENT
                    };
                    let resp = Frame::NONE
                        .fill(fill)
                        .corner_radius(CornerRadius::same(6))
                        .inner_margin(Margin::symmetric(10, 8))
                        .show(ui, |ui| {
                            ui.set_width(ui.available_width());
                            ui.horizontal(|ui| {
                                if selected {
                                    let (bar, _) = ui.allocate_exact_size(Vec2::new(3.0, 16.0), Sense::hover());
                                    ui.painter().rect_filled(bar, CornerRadius::same(2), ACCENT_BLUE);
                                } else {
                                    ui.add_space(3.0);
                                }
                                ui.label(RichText::new(icon).size(14.0));
                                ui.label(
                                    RichText::new(label)
                                        .size(13.5)
                                        .color(if selected { TEXT_PRIMARY } else { TEXT_SECONDARY }),
                                );
                            });
                        })
                        .response
                        .interact(Sense::click());

                    if resp.clicked() {
                        self.active_tab = tab;
                        self.settings.active_nav = format!("{:?}", tab);
                        self.settings.save();
                    }
                    ui.add_space(2.0);
                }

                ui.with_layout(egui::Layout::bottom_up(egui::Align::LEFT), |ui| {
                    ui.label(
                        RichText::new("ESP32 SH1106 · 128×64")
                            .size(11.0)
                            .color(TEXT_SECONDARY),
                    );
                });
            });

        // Persistent Right Live OLED Preview Dock (hidden in Studio where WYSIWYG canvas is central)
        if self.active_tab != NavTab::Studio {
            egui::SidePanel::right("oled_dock")
                .exact_width(340.0)
                .frame(
                    Frame::NONE
                        .fill(BG_SIDEBAR)
                        .stroke(Stroke::new(1.0, BORDER_SUBTLE))
                        .inner_margin(Margin::same(14)),
                )
                .show(ctx, |ui| {
                    ui.label(RichText::new("LIVE OLED PREVIEW").size(11.5).strong().color(TEXT_SECONDARY));
                    ui.add_space(6.0);

                    // Hardware bezel preview
                    if let Some(tex) = &self.oled_tex {
                        let scale = 2.35_f32;
                        let size = Vec2::new(OLED_W as f32 * scale, OLED_H as f32 * scale);
                        Frame::NONE
                            .fill(Color32::from_rgb(8, 9, 12))
                            .stroke(Stroke::new(1.5_f32, Color32::from_rgb(52, 54, 62)))
                            .corner_radius(CornerRadius::same(8))
                            .inner_margin(Margin::same(8))
                            .show(ui, |ui| {
                                ui.image((tex.id(), size));
                            });
                    }

                    ui.add_space(10.0);
                    let cur_name = self
                        .templates
                        .read()
                        .active_template()
                        .map(|t| t.name.clone())
                        .unwrap_or_else(|| "None".to_string());

                    fluent_card(ui, |ui| {
                        ui.label(RichText::new("ACTIVE SCENE").size(11.0).color(TEXT_SECONDARY));
                        ui.label(RichText::new(cur_name).size(14.0).strong().color(TEXT_PRIMARY));
                        ui.add_space(6.0);
                        ui.horizontal(|ui| {
                            if ui.button("◀ Prev").clicked() {
                                let idx = self.templates.write().prev_cycle_template();
                                self.settings.current_template_index = idx;
                                self.settings.save();
                            }
                            if ui.button("Next ▶").clicked() {
                                let idx = self.templates.write().next_cycle_template();
                                self.settings.current_template_index = idx;
                                self.settings.save();
                            }
                        });
                    });

                    ui.add_space(8.0);
                    ui.label(RichText::new("SCENES").size(11.0).strong().color(TEXT_SECONDARY));
                    ui.add_space(4.0);
                    egui::ScrollArea::vertical().show(ui, |ui| {
                        let (items, cur_idx) = {
                            let tf = self.templates.read();
                            let list: Vec<(usize, String, bool)> = tf
                                .templates
                                .iter()
                                .enumerate()
                                .map(|(i, t)| (i, t.name.clone(), t.cycle_active))
                                .collect();
                            (list, tf.current_index)
                        };
                        for (idx, name, cycle) in items {
                            let active = idx == cur_idx;
                            let label = if cycle {
                                format!("{}. {}", idx + 1, name)
                            } else {
                                format!("{}. {} (Skip)", idx + 1, name)
                            };
                            if ui.selectable_label(active, RichText::new(label).size(12.5)).clicked() {
                                self.templates.write().current_index = idx;
                                self.settings.current_template_index = idx;
                                self.settings.save();
                            }
                        }
                    });
                });
        }

        // Main Workspace Area
        egui::CentralPanel::default()
            .frame(Frame::NONE.fill(crate::gui::theme::BG_BASE).inner_margin(Margin::same(18)))
            .show(ctx, |ui| {
                egui::ScrollArea::vertical().show(ui, |ui| match self.active_tab {
                    NavTab::Dashboard => self.ui_dashboard(ui),
                    NavTab::Connection => self.ui_connection(ui),
                    NavTab::Audio => self.ui_audio(ui),
                    NavTab::Studio => self.ui_studio(ui),
                    NavTab::ScreenMirror => self.ui_screen_mirror(ui),
                    NavTab::Settings => self.ui_settings(ui),
                });
            });
    }
}

impl MViewApp {
    fn ui_dashboard(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("Dashboard").size(22.0).strong().color(TEXT_PRIMARY));
        ui.label(
            RichText::new("Real-time PC telemetry, media playback, and ESP32 HUD status.")
                .size(13.0)
                .color(TEXT_SECONDARY),
        );
        ui.add_space(12.0);

        let hw = self.hw.snapshot();
        let media = self.media.state();
        let audio = self.audio.snapshot();

        // Bento Row 1: CPU & RAM
        ui.columns(2, |cols| {
            kpi_card(
                &mut cols[0],
                "CPU UTILIZATION",
                &format!("{:.0}%", hw.cpu_percent),
                &format!("{} MHz · {} Logical Cores", hw.cpu_freq_mhz, hw.cpu_cores),
                Some(hw.cpu_percent / 100.0),
                ACCENT_BLUE,
                Some(&hw.cpu_history),
            );
            kpi_card(
                &mut cols[1],
                "MEMORY (RAM)",
                &format!("{:.0}%", hw.ram_percent),
                &format!("{:.1} GB / {:.1} GB Used", hw.ram_used_gb, hw.ram_total_gb),
                Some(hw.ram_percent / 100.0),
                STATUS_GREEN,
                Some(&hw.ram_history),
            );
        });

        ui.add_space(10.0);

        // Bento Row 2: Network & Power
        ui.columns(2, |cols| {
            kpi_card(
                &mut cols[0],
                "NETWORK & LATENCY",
                &format!("↓ {}  ↑ {}", hw.net_down_str, hw.net_up_str),
                &format!("Ping: {} ms · Disk C: {:.0}% · Up {}", hw.ping_ms, hw.disk_percent, hw.uptime_str),
                None,
                STATUS_AMBER,
                Some(&hw.net_down_history),
            );
            kpi_card(
                &mut cols[1],
                "BATTERY & POWER",
                &format!("PC {}% · ESP {}%", hw.bat_pc_percent, hw.bat_esp_percent),
                if hw.bat_pc_charging {
                    "PC Plugged In (Charging)"
                } else {
                    "PC Running on Battery"
                },
                Some(hw.bat_pc_percent as f32 / 100.0),
                STATUS_GREEN,
                None,
            );
        });

        ui.add_space(10.0);

        // Media & Audio Control Card
        fluent_card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.vertical(|ui| {
                    ui.label(RichText::new("NOW PLAYING (WINDOWS SMTC)").size(11.0).color(TEXT_SECONDARY));
                    ui.label(RichText::new(&media.title).size(16.0).strong().color(TEXT_PRIMARY));
                    ui.label(RichText::new(format!("{} · {}", media.artist, media.status)).size(12.5).color(TEXT_SECONDARY));
                });
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if ui.button("⏭ Next").clicked() {
                        self.media.next();
                    }
                    if ui.button("⏯ Play/Pause").clicked() {
                        self.media.play_pause();
                    }
                    if ui.button("⏮ Prev").clicked() {
                        self.media.prev();
                    }
                });
            });
            ui.add_space(6.0);
            ui.add(
                egui::ProgressBar::new(media.progress_pct / 100.0)
                    .text(format!("{} / {}", media.elapsed_str, media.duration_str)),
            );
            ui.add_space(6.0);
            let mut vol = media.master_volume as f32;
            if ui.add(egui::Slider::new(&mut vol, 0.0..=100.0).text("Master Volume %")).changed() {
                self.media.set_volume(vol as u8);
            }
            ui.add_space(4.0);
            draw_vu_bar(ui, "Output Level", audio.out_vu, audio.out_peak, ACCENT_BLUE);
            draw_vu_bar(ui, "Mic Level", audio.mic_vu, audio.mic_peak, STATUS_GREEN);
        });

        let err = self.comm.last_error();
        if !err.is_empty() {
            ui.add_space(10.0);
            fluent_card(ui, |ui| {
                ui.label(RichText::new(format!("⚠ {}", err)).color(STATUS_RED));
            });
        }
    }

    fn ui_connection(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("Connection & Device Selection").size(22.0).strong().color(TEXT_PRIMARY));
        ui.label(
            RichText::new("Select a paired Bluetooth Classic device (RFCOMM) or a Serial COM port.")
                .size(13.0)
                .color(TEXT_SECONDARY),
        );
        ui.add_space(10.0);

        ui.horizontal(|ui| {
            if ui.button("🔄 Refresh Devices").clicked() {
                self.refresh_devices(false);
            }
            if ui.button("🔍 Scan Bluetooth Nearby (~4s)").clicked() {
                self.refresh_devices(true);
            }
            if ui.button("🖥 Simulate Virtual").clicked() {
                self.comm.start_simulation();
            }
            if self.comm.state() != CommState::Disconnected && ui.button("⏹ Disconnect").clicked() {
                self.comm.disconnect();
            }
        });

        let err = self.comm.last_error();
        if !err.is_empty() {
            ui.add_space(8.0);
            fluent_card(ui, |ui| {
                ui.label(RichText::new(format!("⚠ {}", err)).color(STATUS_RED));
            });
        }

        ui.add_space(10.0);
        ui.columns(2, |cols| {
            fluent_card(&mut cols[0], |ui| {
                ui.label(RichText::new("📶 Select Bluetooth Device (RFCOMM)").size(14.5).strong().color(TEXT_PRIMARY));
                ui.label(RichText::new("Direct SPP socket — no COM port guessing needed.").size(11.5).color(TEXT_SECONDARY));
                ui.add_space(8.0);

                if self.bt_devices.is_empty() {
                    ui.label(RichText::new("No paired Bluetooth devices found.").color(TEXT_SECONDARY));
                } else {
                    for (i, dev) in self.bt_devices.iter().enumerate() {
                        let sel = self.selected_bt_idx == Some(i);
                        let badge = if dev.is_mview { " ★ MView" } else { "" };
                        let conn = if dev.connected { " · Connected" } else { "" };
                        let label = format!("{}{}{}\n{}", dev.name, badge, conn, dev.mac_str);
                        if ui.selectable_label(sel, label).clicked() {
                            self.selected_bt_idx = Some(i);
                        }
                    }
                }

                ui.add_space(10.0);
                if let Some(idx) = self.selected_bt_idx {
                    if let Some(dev) = self.bt_devices.get(idx).cloned() {
                        let btn = egui::Button::new(
                            RichText::new(format!("⚡ Connect Bluetooth: {}", dev.name)).color(Color32::WHITE),
                        )
                        .fill(ACCENT_BLUE_DIM);
                        if ui.add(btn).clicked() {
                            self.settings.selected_bt_mac = dev.mac_str.clone();
                            self.settings.connection_mode = "bluetooth".to_string();
                            self.settings.save();
                            self.comm.connect(ConnectTarget::BluetoothRfcomm {
                                mac_u64: dev.mac_u64,
                                name: dev.name,
                            });
                        }
                    }
                }
            });

            fluent_card(&mut cols[1], |ui| {
                ui.label(RichText::new("🔌 Select COM Port (USB / Virtual)").size(14.5).strong().color(TEXT_PRIMARY));
                ui.label(RichText::new("USB-UART bridge (CH340/CP2102) or BT Virtual COM.").size(11.5).color(TEXT_SECONDARY));
                ui.add_space(8.0);

                if self.serial_ports.is_empty() {
                    ui.label(RichText::new("No COM ports detected.").color(TEXT_SECONDARY));
                } else {
                    for (i, port) in self.serial_ports.iter().enumerate() {
                        let sel = self.selected_com_idx == Some(i);
                        if ui.selectable_label(sel, &port.display_name).clicked() {
                            self.selected_com_idx = Some(i);
                        }
                    }
                }

                ui.add_space(8.0);
                ui.horizontal(|ui| {
                    ui.label("Baud:");
                    for baud in [115200u32, 230400, 460800, 921600] {
                        ui.selectable_value(&mut self.settings.baud_rate, baud, format!("{}", baud));
                    }
                });

                ui.add_space(10.0);
                if let Some(idx) = self.selected_com_idx {
                    if let Some(port) = self.serial_ports.get(idx).cloned() {
                        let btn = egui::Button::new(
                            RichText::new(format!("⚡ Connect Serial: {}", port.port_name)).color(Color32::WHITE),
                        )
                        .fill(ACCENT_BLUE_DIM);
                        if ui.add(btn).clicked() {
                            self.settings.selected_port = port.port_name.clone();
                            self.settings.connection_mode = "serial".to_string();
                            self.settings.save();
                            self.comm.connect(ConnectTarget::SerialCom {
                                port_name: port.port_name,
                                baud_rate: self.settings.baud_rate,
                            });
                        }
                    }
                }
            });
        });

        ui.add_space(10.0);

        // Device Information Card
        let hw_snap = self.hw.snapshot();
        fluent_card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("ℹ Device Information").size(14.5).strong().color(TEXT_PRIMARY));
                ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                    if self.comm.state() == CommState::Connected && ui.button("📡 Ping ESP32").clicked() {
                        self.comm.send_command_bytes(build_response("PING", None));
                    }
                });
            });
            ui.add_space(6.0);

            ui.columns(2, |info_cols| {
                // Left: Active ESP32 Stream Info
                info_cols[0].group(|ui| {
                    ui.label(RichText::new("Active Connection & ESP32").size(12.5).strong().color(ACCENT_BLUE));
                    let st = self.comm.state();
                    let target = self.comm.active_target();
                    let pkt_bytes = self.comm.last_compressed_size();
                    let ratio = if pkt_bytes > 0 && pkt_bytes < 1024 {
                        format!("{} B ({:.0}% saved)", pkt_bytes, (1.0 - pkt_bytes as f32 / 1024.0) * 100.0)
                    } else {
                        format!("{} B (Raw)", pkt_bytes)
                    };

                    ui.label(format!("Status: {:?}", st));
                    ui.label(format!("Target: {}", if target.is_empty() { "-" } else { &target }));
                    ui.label(format!("ESP32 Battery: {}%", hw_snap.bat_esp_percent));
                    ui.label(format!("Stream FPS: {:.1} / {} FPS", self.comm.fps_actual(), self.settings.target_fps));
                    ui.label(format!("Frames Sent: {}  |  Dropped: {}", self.comm.total_frames_sent(), self.comm.dropped_frames()));
                    ui.label(format!("Last Packet: {}", ratio));
                });

                // Right: Selected Device Hardware Info (BT & COM)
                info_cols[1].group(|ui| {
                    ui.label(RichText::new("Selected Hardware Details").size(12.5).strong().color(ACCENT_BLUE));
                    if let Some(bt) = self.selected_bt_idx.and_then(|i| self.bt_devices.get(i)) {
                        ui.label(format!("BT Name: {}", bt.name));
                        ui.label(format!("BT MAC: {}", bt.mac_str));
                        ui.label(format!(
                            "BT Flags: Paired={} · Remembered={} · Connected={}",
                            if bt.authenticated { "Yes" } else { "No" },
                            if bt.remembered { "Yes" } else { "No" },
                            if bt.connected { "Yes" } else { "No" }
                        ));
                    } else {
                        ui.label(RichText::new("BT Device: None selected").color(TEXT_SECONDARY));
                    }

                    ui.separator();

                    if let Some(sp) = self.selected_com_idx.and_then(|i| self.serial_ports.get(i)) {
                        ui.label(format!("COM Port: {} ({})", sp.port_name, sp.port_type_label));
                        ui.label(format!("Product: {}  |  Mfg: {}", sp.product, sp.manufacturer));
                        ui.label(format!("USB VID:PID: {}  |  S/N: {}", sp.vid_pid, sp.serial_number));
                    } else {
                        ui.label(RichText::new("COM Port: None selected").color(TEXT_SECONDARY));
                    }
                });
            });
        });

        ui.add_space(10.0);
        fluent_card(ui, |ui| {
            ui.label(RichText::new("Streaming & Hardware Options").size(14.0).strong().color(TEXT_PRIMARY));
            ui.add_space(6.0);
            let mut fps = self.settings.target_fps as i32;
            if ui.add(egui::Slider::new(&mut fps, 10..=60).text("Target Stream FPS")).changed() {
                self.settings.target_fps = fps as u32;
                self.comm.set_target_fps(self.settings.target_fps);
                self.target_fps_shared.store(self.settings.target_fps, Ordering::Relaxed);
                self.settings.save();
            }
            if ui.checkbox(&mut self.settings.compression_enabled, "PackBits RLE Compression (recommended for Bluetooth)").changed() {
                self.comm.set_compression(self.settings.compression_enabled);
                self.settings.save();
            }
            let mut contrast = self.settings.hardware_contrast as i32;
            if ui.add(egui::Slider::new(&mut contrast, 10..=255).text("OLED Hardware Contrast")).changed() {
                self.settings.hardware_contrast = contrast as u8;
                self.comm.send_contrast(self.settings.hardware_contrast);
                self.settings.save();
            }
        });
    }

    fn ui_audio(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("Audio Engine & FFT Spectrum").size(22.0).strong().color(TEXT_PRIMARY));
        ui.label(
            RichText::new("WASAPI Loopback & Microphone monitoring with 5-mode real-time FFT.")
                .size(13.0)
                .color(TEXT_SECONDARY),
        );
        ui.add_space(10.0);

        let snap = self.audio.snapshot();
        fluent_card(ui, |ui| {
            draw_fft_visualizer(ui, &snap.spectrum, &snap.spectrum_peaks, 130.0);
            ui.add_space(8.0);
            draw_vu_bar(ui, "Output Master", snap.out_vu, snap.out_peak, ACCENT_BLUE);
            draw_vu_bar(ui, "Microphone", snap.mic_vu, snap.mic_peak, STATUS_GREEN);
            if self.settings.auto_gain_output || self.settings.auto_gain_mic {
                ui.add_space(4.0);
                let out_lbl = if self.settings.auto_gain_output {
                    format!("{:.1}x", snap.agc_out_gain)
                } else {
                    "OFF".to_string()
                };
                let mic_lbl = if self.settings.auto_gain_mic {
                    format!("{:.1}x", snap.agc_mic_gain)
                } else {
                    "OFF".to_string()
                };
                ui.label(
                    RichText::new(format!("Auto Gain (AGC) · Out: {} · Mic: {}", out_lbl, mic_lbl))
                        .size(11.5)
                        .color(ACCENT_BLUE),
                );
            }
        });

        ui.add_space(10.0);
        fluent_card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("Audio Input / Output Devices").size(14.0).strong());
                if ui.button("🔄 Refresh").clicked() {
                    self.audio_out_devs = AudioEngine::list_output_devices();
                    self.audio_in_devs = AudioEngine::list_input_devices();
                }
            });
            ui.add_space(6.0);
            let cur_out = self
                .settings
                .audio_output_device
                .as_ref()
                .and_then(|v| v.as_str())
                .unwrap_or("Default Output")
                .to_string();
            egui::ComboBox::from_label("Output (Loopback)")
                .selected_text(&cur_out)
                .show_ui(ui, |ui| {
                    if ui.selectable_label(self.settings.audio_output_device.is_none(), "Default Output").clicked() {
                        self.settings.audio_output_device = None;
                        self.audio.set_devices(None, self.settings.audio_mic_device.clone());
                    }
                    for d in &self.audio_out_devs {
                        if ui.selectable_label(cur_out == d.name, &d.name).clicked() {
                            self.settings.audio_output_device = Some(serde_json::Value::String(d.name.clone()));
                            self.audio.set_devices(Some(d.name.clone()), self.settings.audio_mic_device.clone());
                        }
                    }
                });

            let cur_mic = self
                .settings
                .audio_mic_device
                .clone()
                .unwrap_or_else(|| "Default Mic".to_string());
            egui::ComboBox::from_label("Microphone Input")
                .selected_text(&cur_mic)
                .show_ui(ui, |ui| {
                    if ui.selectable_label(self.settings.audio_mic_device.is_none(), "Default Mic").clicked() {
                        self.settings.audio_mic_device = None;
                        self.audio.set_devices(
                            self.settings.audio_output_device.as_ref().and_then(|v| v.as_str()).map(String::from),
                            None,
                        );
                    }
                    for d in &self.audio_in_devs {
                        if ui.selectable_label(cur_mic == d.name, &d.name).clicked() {
                            self.settings.audio_mic_device = Some(d.name.clone());
                            self.audio.set_devices(
                                self.settings.audio_output_device.as_ref().and_then(|v| v.as_str()).map(String::from),
                                Some(d.name.clone()),
                            );
                        }
                    }
                });
        });

        ui.add_space(10.0);
        fluent_card(ui, |ui| {
            ui.label(RichText::new("Spectrum & Gain Calibration").size(14.0).strong());
            ui.add_space(6.0);
            let mut changed = false;
            ui.horizontal(|ui| {
                changed |= ui
                    .checkbox(
                        &mut self.settings.auto_gain_output,
                        "Auto Gain Output (AGC)",
                    )
                    .changed();
                changed |= ui
                    .checkbox(
                        &mut self.settings.auto_gain_mic,
                        "Auto Gain Mic (AGC)",
                    )
                    .changed();
            });
            ui.horizontal(|ui| {
                ui.label("Source:");
                for s in ["output", "mic", "split", "mix"] {
                    if ui.selectable_value(&mut self.settings.audio_spec_source, s.to_string(), s).changed() {
                        changed = true;
                    }
                }
            });
            ui.horizontal(|ui| {
                ui.label("Algorithm:");
                for alg in ["pink_noise", "logarithmic", "mel", "linear", "bark"] {
                    if ui.selectable_value(&mut self.settings.spectrum_algorithm, alg.to_string(), alg).changed() {
                        changed = true;
                    }
                }
            });
            changed |= ui.add(egui::Slider::new(&mut self.settings.output_gain, 0.2..=4.0).text("Output Gain")).changed();
            changed |= ui.add(egui::Slider::new(&mut self.settings.mic_gain, 0.2..=6.0).text("Mic Gain")).changed();
            changed |= ui.add(egui::Slider::new(&mut self.settings.treble_boost, 0.0..=2.0).text("Treble Boost")).changed();
            changed |= ui.add(egui::Slider::new(&mut self.settings.spectrum_dynamic_range, 16.0..=72.0).text("Dynamic Range (dB)")).changed();
            changed |= ui.add(egui::Slider::new(&mut self.settings.decay_speed, 0.05..=0.8).text("Decay Speed")).changed();

            if changed {
                self.audio.update_config(AudioConfig {
                    output_gain: self.settings.output_gain,
                    mic_gain: self.settings.mic_gain,
                    treble_boost: self.settings.treble_boost,
                    dynamic_range: self.settings.spectrum_dynamic_range,
                    decay_speed: self.settings.decay_speed,
                    spec_source: self.settings.audio_spec_source.clone(),
                    algorithm: self.settings.spectrum_algorithm.clone(),
                    auto_gain_output: self.settings.auto_gain_output,
                    auto_gain_mic: self.settings.auto_gain_mic,
                });
                self.settings.save();
            }
        });
    }

    fn ui_studio(&mut self, ui: &mut egui::Ui) {
        ui.horizontal(|ui| {
            ui.label(RichText::new("Layout Studio (Interactive WYSIWYG)").size(22.0).strong().color(TEXT_PRIMARY));
            ui.with_layout(egui::Layout::right_to_left(egui::Align::Center), |ui| {
                if ui.button("💾 Save Templates").clicked() {
                    self.templates.read().save();
                    self.studio_status = "Saved to templates.json".to_string();
                }
                if ui.button("➕ New Scene").clicked() {
                    let mut tf = self.templates.write();
                    let idx = tf.templates.len() + 1;
                    tf.templates.push(TemplateDef {
                        name: format!("Custom Scene {}", idx),
                        cycle_active: true,
                        widgets: Vec::new(),
                    });
                    tf.current_index = tf.templates.len() - 1;
                    self.selected_widget_idx = None;
                    tf.save();
                }
            });
        });

        // Scene selector pills
        ui.horizontal_wrapped(|ui| {
            let (names, cur_idx) = {
                let tf = self.templates.read();
                let list: Vec<(usize, String)> = tf
                    .templates
                    .iter()
                    .enumerate()
                    .map(|(i, t)| (i, t.name.clone()))
                    .collect();
                (list, tf.current_index)
            };
            for (idx, name) in names {
                let active = idx == cur_idx;
                if ui.selectable_label(active, format!("{}. {}", idx + 1, name)).clicked() {
                    self.templates.write().current_index = idx;
                    self.settings.current_template_index = idx;
                    self.selected_widget_idx = None;
                    self.settings.save();
                }
            }
        });
        ui.add_space(8.0);

        // Interactive 4x Canvas (512x256)
        fluent_card(ui, |ui| {
            ui.label(RichText::new("Click any widget on the OLED canvas to select, drag to move (1px snap).").size(12.0).color(TEXT_SECONDARY));
            ui.add_space(6.0);

            let scale = 4.0_f32;
            let canvas_size = Vec2::new(OLED_W as f32 * scale, OLED_H as f32 * scale);

            if let Some(tex) = &self.oled_tex {
                let (rect, resp) = ui.allocate_exact_size(canvas_size, Sense::click_and_drag());
                let painter = ui.painter();
                painter.image(
                    tex.id(),
                    rect,
                    Rect::from_min_max(Pos2::ZERO, Pos2::new(1.0, 1.0)),
                    Color32::WHITE,
                );
                painter.rect_stroke(rect, CornerRadius::ZERO, Stroke::new(1.5_f32, BORDER_SUBTLE), egui::StrokeKind::Outside);

                let mut tf = self.templates.write();
                let cidx = tf.current_index;
                if let Some(tmpl) = tf.templates.get_mut(cidx) {
                    // Click to select widget
                    if resp.clicked() || resp.drag_started() {
                        if let Some(pos) = resp.interact_pointer_pos() {
                            let ox = ((pos.x - rect.left()) / scale) as i32;
                            let oy = ((pos.y - rect.top()) / scale) as i32;
                            let hit = tmpl.widgets.iter().enumerate().rev().find(|(_, w)| {
                                w.visible && ox >= w.x && ox <= w.x + w.w && oy >= w.y && oy <= w.y + w.h
                            });
                            self.selected_widget_idx = hit.map(|(i, _)| i);
                            self.drag_accum = Vec2::ZERO;
                        }
                    }

                    // Drag selected widget
                    if resp.dragged() {
                        if let Some(widx) = self.selected_widget_idx {
                            if let Some(w) = tmpl.widgets.get_mut(widx) {
                                self.drag_accum += resp.drag_delta();
                                let dx = (self.drag_accum.x / scale).trunc() as i32;
                                let dy = (self.drag_accum.y / scale).trunc() as i32;
                                if dx != 0 || dy != 0 {
                                    w.x = (w.x + dx).clamp(0, (OLED_W as i32 - w.w).max(0));
                                    w.y = (w.y + dy).clamp(0, (OLED_H as i32 - w.h).max(0));
                                    self.drag_accum.x -= dx as f32 * scale;
                                    self.drag_accum.y -= dy as f32 * scale;
                                }
                            }
                        }
                    }

                    // Draw bounding box on selected widget
                    if let Some(widx) = self.selected_widget_idx {
                        if let Some(w) = tmpl.widgets.get(widx) {
                            let wrect = Rect::from_min_size(
                                Pos2::new(rect.left() + w.x as f32 * scale, rect.top() + w.y as f32 * scale),
                                Vec2::new(w.w as f32 * scale, w.h as f32 * scale),
                            );
                            painter.rect_stroke(wrect, CornerRadius::ZERO, Stroke::new(1.5_f32, ACCENT_BLUE), egui::StrokeKind::Outside);
                            painter.rect_filled(Rect::from_center_size(wrect.min, Vec2::splat(6.0)), CornerRadius::ZERO, ACCENT_BLUE);
                            painter.rect_filled(Rect::from_center_size(wrect.max, Vec2::splat(6.0)), CornerRadius::ZERO, ACCENT_BLUE);
                        }
                    }
                }
            }
        });

        ui.add_space(10.0);
        {
            let mut tf = self.templates.write();
            let cidx = tf.current_index;
            if let Some(tmpl) = tf.templates.get_mut(cidx) {
            fluent_card(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.label("Scene Name:");
                    ui.text_edit_singleline(&mut tmpl.name);
                    ui.checkbox(&mut tmpl.cycle_active, "Include in Cycle");
                });
                ui.add_space(6.0);
                ui.horizontal_wrapped(|ui| {
                    ui.label(RichText::new("Add:").strong());
                    for wtype in ["text", "vu_meter", "spectrum", "progress_bar", "graph", "battery", "icon", "shape", "screen_mirror"] {
                        if ui.button(format!("+ {}", wtype)).clicked() {
                            tmpl.widgets.push(WidgetDef {
                                widget_type: wtype.to_string(),
                                name: format!("{}_{}", wtype, tmpl.widgets.len() + 1),
                                x: 4,
                                y: 4,
                                w: if wtype == "screen_mirror" { 128 } else { 48 },
                                h: if wtype == "screen_mirror" { 64 } else { 14 },
                                visible: true,
                                z_index: 0,
                                template: if wtype == "text" { "{cpu}%".to_string() } else { String::new() },
                                font_size: 8,
                                font_family: "Pixel (Classic 5x7)".to_string(),
                                align: "left".to_string(),
                                valign: "center".to_string(),
                                line_spacing: 2,
                                marquee: false,
                                marquee_speed: 2,
                                inverted: false,
                                source: "output".to_string(),
                                style: "analog_needle".to_string(),
                                show_labels: true,
                                peak_hold: true,
                                num_bands: 16,
                                bar_gap: 1,
                                metric: "cpu".to_string(),
                                orientation: "horizontal".to_string(),
                                show_border: true,
                                icon_name: "cpu_8".to_string(),
                                shape_type: "rect_outline".to_string(),
                            });
                            self.selected_widget_idx = Some(tmpl.widgets.len() - 1);
                        }
                    }
                });
            });

            ui.add_space(10.0);
            ui.columns(2, |cols| {
                fluent_card(&mut cols[0], |ui| {
                    ui.label(RichText::new("Layers / Widgets").size(14.0).strong());
                    ui.add_space(4.0);
                    for (idx, w) in tmpl.widgets.iter().enumerate() {
                        let sel = self.selected_widget_idx == Some(idx);
                        let vis = if w.visible { "👁" } else { "🚫" };
                        if ui.selectable_label(sel, format!("{} [{}] {}", vis, w.widget_type, w.name)).clicked() {
                            self.selected_widget_idx = Some(idx);
                        }
                    }
                });

                fluent_card(&mut cols[1], |ui| {
                    ui.label(RichText::new("Widget Inspector").size(14.0).strong());
                    ui.add_space(4.0);
                    if let Some(widx) = self.selected_widget_idx {
                        if let Some(w) = tmpl.widgets.get_mut(widx) {
                            ui.horizontal(|ui| {
                                ui.checkbox(&mut w.visible, "Visible");
                                ui.text_edit_singleline(&mut w.name);
                            });
                            ui.horizontal(|ui| {
                                ui.add(egui::DragValue::new(&mut w.x).prefix("X: ").range(0..=127));
                                ui.add(egui::DragValue::new(&mut w.y).prefix("Y: ").range(0..=63));
                                ui.add(egui::DragValue::new(&mut w.w).prefix("W: ").range(1..=128));
                                ui.add(egui::DragValue::new(&mut w.h).prefix("H: ").range(1..=64));
                            });
                            match w.widget_type.as_str() {
                                "text" => {
                                    ui.text_edit_singleline(&mut w.template);
                                    ui.horizontal(|ui| {
                                        ui.checkbox(&mut w.marquee, "Marquee");
                                        ui.checkbox(&mut w.inverted, "Inverted");
                                        ui.selectable_value(&mut w.font_size, 8, "1x");
                                        ui.selectable_value(&mut w.font_size, 16, "2x");
                                    });
                                    ui.horizontal(|ui| {
                                        for a in ["left", "center", "right"] {
                                            ui.selectable_value(&mut w.align, a.to_string(), a);
                                        }
                                    });
                                }
                                "vu_meter" => {
                                    ui.horizontal(|ui| {
                                        ui.selectable_value(&mut w.source, "output".to_string(), "Output");
                                        ui.selectable_value(&mut w.source, "mic".to_string(), "Mic");
                                    });
                                    ui.horizontal(|ui| {
                                        for st in ["analog_needle", "segmented_led", "solid"] {
                                            ui.selectable_value(&mut w.style, st.to_string(), st);
                                        }
                                    });
                                }
                                "spectrum" => {
                                    let mut b = w.num_bands as i32;
                                    if ui.add(egui::Slider::new(&mut b, 4..=64).text("Bands")).changed() {
                                        w.num_bands = b as usize;
                                    }
                                    ui.checkbox(&mut w.peak_hold, "Peak Hold");
                                }
                                "progress_bar" | "graph" | "battery" => {
                                    ui.horizontal_wrapped(|ui| {
                                        for m in ["cpu", "ram", "disk", "vol", "media_progress", "bat_pc", "bat_esp", "net_down", "net_up"] {
                                            ui.selectable_value(&mut w.metric, m.to_string(), m);
                                        }
                                    });
                                }
                                "icon" => {
                                    ui.horizontal_wrapped(|ui| {
                                        for ic in ALL_ICONS {
                                            ui.selectable_value(&mut w.icon_name, (*ic).to_string(), *ic);
                                        }
                                    });
                                }
                                "shape" => {
                                    ui.horizontal(|ui| {
                                        for st in ["line_h", "line_v", "rect_outline", "rect_fill", "rect_invert"] {
                                            ui.selectable_value(&mut w.shape_type, st.to_string(), st);
                                        }
                                    });
                                }
                                _ => {}
                            }
                            ui.add_space(6.0);
                            if ui.button("🗑 Delete Widget").clicked() {
                                tmpl.widgets.remove(widx);
                                self.selected_widget_idx = None;
                            }
                        }
                    } else {
                        ui.label(RichText::new("Select a widget on the canvas or layer list.").color(TEXT_SECONDARY));
                    }
                });
            });
            }
        }

        ui.add_space(10.0);
        fluent_card(ui, |ui| {
            ui.horizontal(|ui| {
                ui.label(RichText::new("JSON Import / Export").size(13.5).strong());
                if ui.button("📋 Export Active Scene").clicked() {
                    if let Some(t) = self.templates.read().active_template() {
                        if let Ok(j) = serde_json::to_string_pretty(t) {
                            self.json_import_buf = j;
                            self.studio_status = "Exported active scene JSON".to_string();
                        }
                    }
                }
                if ui.button("📥 Import Scene").clicked() {
                    if let Ok(t) = serde_json::from_str::<TemplateDef>(&self.json_import_buf) {
                        let mut tf = self.templates.write();
                        tf.templates.push(t);
                        tf.current_index = tf.templates.len() - 1;
                        tf.save();
                        self.studio_status = "Imported scene!".to_string();
                    } else {
                        self.studio_status = "Invalid JSON!".to_string();
                    }
                }
                if !self.studio_status.is_empty() {
                    ui.label(RichText::new(&self.studio_status).color(STATUS_GREEN));
                }
            });
            ui.text_edit_multiline(&mut self.json_import_buf);
        });
    }

    fn ui_screen_mirror(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("Live Screen Mirror").size(22.0).strong().color(TEXT_PRIMARY));
        ui.label(
            RichText::new("Hardware-accelerated GDI capture streamed to 128×64 OLED.")
                .size(13.0)
                .color(TEXT_SECONDARY),
        );
        ui.add_space(10.0);

        fluent_card(ui, |ui| {
            ui.horizontal(|ui| {
                if ui.selectable_label(matches!(self.mirror_mode, MirrorMode::EntireScreen), "🖥 Entire Screen").clicked() {
                    self.mirror_mode = MirrorMode::EntireScreen;
                }
                if ui.selectable_label(matches!(self.mirror_mode, MirrorMode::SpecificWindow(_)), "🪟 Specific Window").clicked() {
                    self.windows_list = list_visible_windows();
                    if let Some(first) = self.windows_list.first() {
                        self.mirror_mode = MirrorMode::SpecificWindow(first.hwnd_val);
                    }
                }
                if ui.selectable_label(matches!(self.mirror_mode, MirrorMode::SpecificArea { .. }), "✂ Specific Area").clicked() {
                    self.mirror_mode = MirrorMode::SpecificArea {
                        x: self.mirror_area_x,
                        y: self.mirror_area_y,
                        w: self.mirror_area_w,
                        h: self.mirror_area_h,
                    };
                }
            });
            ui.add_space(6.0);
            ui.checkbox(&mut self.mirror_dither, "Bayer 4×4 Ordered Dithering (recommended for video/photos)");

            if let MirrorMode::SpecificWindow(cur_hwnd) = self.mirror_mode {
                ui.add_space(6.0);
                if ui.button("🔄 Refresh Windows").clicked() {
                    self.windows_list = list_visible_windows();
                }
                for win in &self.windows_list {
                    if ui.selectable_label(win.hwnd_val == cur_hwnd, &win.title).clicked() {
                        self.mirror_mode = MirrorMode::SpecificWindow(win.hwnd_val);
                    }
                }
            } else if let MirrorMode::SpecificArea { .. } = self.mirror_mode {
                ui.horizontal(|ui| {
                    ui.add(egui::DragValue::new(&mut self.mirror_area_x).prefix("X: "));
                    ui.add(egui::DragValue::new(&mut self.mirror_area_y).prefix("Y: "));
                    ui.add(egui::DragValue::new(&mut self.mirror_area_w).prefix("W: ").range(64..=3840));
                    ui.add(egui::DragValue::new(&mut self.mirror_area_h).prefix("H: ").range(32..=2160));
                });
                self.mirror_mode = MirrorMode::SpecificArea {
                    x: self.mirror_area_x,
                    y: self.mirror_area_y,
                    w: self.mirror_area_w,
                    h: self.mirror_area_h,
                };
            }

            ui.add_space(8.0);
            *self.mirror_cfg.write() = (self.mirror_mode.clone(), self.mirror_dither);
            let mirror_scene_idx = self
                .templates
                .read()
                .templates
                .iter()
                .position(|t| t.widgets.iter().any(|w| w.widget_type == "screen_mirror"));
            if let Some(idx) = mirror_scene_idx {
                let btn = egui::Button::new(RichText::new("▶ Switch to Screen Mirror Scene").color(Color32::WHITE))
                    .fill(ACCENT_BLUE_DIM);
                if ui.add(btn).clicked() {
                    self.templates.write().current_index = idx;
                    self.settings.current_template_index = idx;
                    self.settings.save();
                }
            }
        });
    }

    fn ui_settings(&mut self, ui: &mut egui::Ui) {
        ui.label(RichText::new("Settings").size(22.0).strong().color(TEXT_PRIMARY));
        ui.add_space(10.0);

        fluent_card(ui, |ui| {
            ui.label(RichText::new("OLED Display & Floating Mini-HUD").size(14.5).strong());
            ui.add_space(6.0);
            ui.horizontal(|ui| {
                ui.label("Phosphor Glow:");
                for glow in ["Cyan", "Amber", "White", "Green"] {
                    if ui.selectable_value(&mut self.settings.oled_glow, glow.to_string(), glow).changed() {
                        self.settings.save();
                    }
                }
            });
            if ui.add(egui::Slider::new(&mut self.settings.floating_scale, 2.0..=5.0).text("Floating HUD Scale")).changed() {
                self.settings.save();
            }
        });

        ui.add_space(10.0);
        fluent_card(ui, |ui| {
            ui.label(RichText::new("System Tray & Background").size(14.5).strong());
            ui.add_space(6.0);
            if ui.checkbox(&mut self.settings.minimize_to_tray, "Minimize to System Tray when closing window (X)").changed() {
                self.settings.save();
            }
        });
    }
}
