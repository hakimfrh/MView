//! Windows System Tray integration via tray-icon + muda
//! Uses native event handlers so tray clicks & Exit work even when the main window is hidden.

use std::time::Duration;

use crossbeam_channel::{unbounded, Receiver};
use eframe::egui;
use muda::{Menu, MenuEvent, MenuItem, PredefinedMenuItem};
use tray_icon::{Icon, TrayIcon, TrayIconBuilder, TrayIconEvent};

const ICON_BYTES: &[u8] = include_bytes!("../../assets/icon.ico");

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TrayAction {
    ShowWindow,
    NextScene,
    PrevScene,
    ToggleFloating,
    Disconnect,
    Exit,
}

pub struct SystemTray {
    _tray: TrayIcon,
    action_rx: Receiver<TrayAction>,
}

impl SystemTray {
    pub fn new(egui_ctx: egui::Context) -> Option<Self> {
        let img = image::load_from_memory(ICON_BYTES).ok()?.to_rgba8();
        let (w, h) = img.dimensions();
        let icon = Icon::from_rgba(img.into_raw(), w, h).ok()?;

        let menu = Menu::new();
        let item_show = MenuItem::new("Open MView Studio", true, None);
        let item_next = MenuItem::new("Next Scene", true, None);
        let item_prev = MenuItem::new("Previous Scene", true, None);
        let item_float = MenuItem::new("Toggle Floating HUD", true, None);
        let item_disc = MenuItem::new("Disconnect ESP32", true, None);
        let item_exit = MenuItem::new("Exit MView Studio", true, None);

        let id_show = item_show.id().clone();
        let id_next = item_next.id().clone();
        let id_prev = item_prev.id().clone();
        let id_float = item_float.id().clone();
        let id_disc = item_disc.id().clone();
        let id_exit = item_exit.id().clone();

        let _ = menu.append(&item_show);
        let _ = menu.append(&PredefinedMenuItem::separator());
        let _ = menu.append(&item_next);
        let _ = menu.append(&item_prev);
        let _ = menu.append(&item_float);
        let _ = menu.append(&PredefinedMenuItem::separator());
        let _ = menu.append(&item_disc);
        let _ = menu.append(&PredefinedMenuItem::separator());
        let _ = menu.append(&item_exit);

        let tray = TrayIconBuilder::new()
            .with_menu(Box::new(menu))
            .with_tooltip("MView Studio (Rust)")
            .with_icon(icon)
            .build()
            .ok()?;

        let (tx, rx) = unbounded::<TrayAction>();

        let tx_tray = tx.clone();
        let ctx_tray = egui_ctx.clone();
        TrayIconEvent::set_event_handler(Some(move |ev: TrayIconEvent| {
            if matches!(ev, TrayIconEvent::DoubleClick { .. }) {
                let _ = tx_tray.send(TrayAction::ShowWindow);
                ctx_tray.request_repaint();
            }
        }));

        let tx_menu = tx;
        let ctx_menu = egui_ctx;
        MenuEvent::set_event_handler(Some(move |ev: MenuEvent| {
            let act = if ev.id == id_show {
                Some(TrayAction::ShowWindow)
            } else if ev.id == id_next {
                Some(TrayAction::NextScene)
            } else if ev.id == id_prev {
                Some(TrayAction::PrevScene)
            } else if ev.id == id_float {
                Some(TrayAction::ToggleFloating)
            } else if ev.id == id_disc {
                Some(TrayAction::Disconnect)
            } else if ev.id == id_exit {
                // Guarantee process exit even if main window is hidden and winit throttles repaints
                std::thread::spawn(|| {
                    std::thread::sleep(Duration::from_millis(150));
                    std::process::exit(0);
                });
                Some(TrayAction::Exit)
            } else {
                None
            };

            if let Some(a) = act {
                let _ = tx_menu.send(a);
                ctx_menu.request_repaint();
            }
        }));

        Some(Self {
            _tray: tray,
            action_rx: rx,
        })
    }

    pub fn poll_actions(&self) -> Vec<TrayAction> {
        let mut actions = Vec::new();
        while let Ok(act) = self.action_rx.try_recv() {
            actions.push(act);
        }
        actions
    }
}
