#![windows_subsystem = "windows"]

mod core;
mod engine;
mod gui;

use eframe::egui;
use gui::app::MViewApp;

const ICON_BYTES: &[u8] = include_bytes!("../assets/icon.ico");

fn load_app_icon() -> Option<egui::IconData> {
    let img = image::load_from_memory(ICON_BYTES).ok()?.to_rgba8();
    let (width, height) = img.dimensions();
    Some(egui::IconData {
        rgba: img.into_raw(),
        width,
        height,
    })
}

fn main() -> eframe::Result<()> {
    let start_floating = std::env::args().any(|a| a == "--floating");

    let mut viewport = egui::ViewportBuilder::default()
        .with_title("MView Studio v3.0 (Rust)")
        .with_inner_size([1060.0, 700.0])
        .with_min_inner_size([860.0, 560.0]);

    if let Some(icon) = load_app_icon() {
        viewport = viewport.with_icon(std::sync::Arc::new(icon));
    }

    if start_floating {
        viewport = viewport.with_visible(false);
    }

    let options = eframe::NativeOptions {
        viewport,
        ..Default::default()
    };

    eframe::run_native(
        "MView Studio",
        options,
        Box::new(move |cc| Ok(Box::new(MViewApp::new(cc, start_floating)))),
    )
}
