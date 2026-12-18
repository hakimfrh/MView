//! Windows 11 Fluent Dark Theme & Reusable UI Components

use std::collections::VecDeque;

use egui::{
    Align2, Color32, CornerRadius, FontId, Frame, Margin, Pos2, Rect, Sense, Stroke, Ui, Vec2,
};

pub const BG_BASE: Color32 = Color32::from_rgb(24, 24, 27);       // #18181B
pub const BG_SIDEBAR: Color32 = Color32::from_rgb(30, 30, 34);    // #1E1E22
pub const BG_CARD: Color32 = Color32::from_rgb(39, 39, 44);       // #27272C
pub const BG_CARD_ALT: Color32 = Color32::from_rgb(46, 46, 52);   // #2E2E34
pub const BORDER_SUBTLE: Color32 = Color32::from_rgb(60, 60, 68); // #3C3C44
pub const ACCENT_BLUE: Color32 = Color32::from_rgb(76, 194, 255); // #4CC2FF (Win11 Fluent)
pub const ACCENT_BLUE_DIM: Color32 = Color32::from_rgb(0, 120, 212);
pub const STATUS_GREEN: Color32 = Color32::from_rgb(74, 222, 128);
pub const STATUS_AMBER: Color32 = Color32::from_rgb(251, 191, 36);
pub const STATUS_RED: Color32 = Color32::from_rgb(248, 113, 113);
pub const TEXT_PRIMARY: Color32 = Color32::from_rgb(244, 244, 245);
pub const TEXT_SECONDARY: Color32 = Color32::from_rgb(161, 161, 170);

pub fn apply_fluent_dark(ctx: &egui::Context) {
    let mut style = (*ctx.style()).clone();
    style.spacing.item_spacing = Vec2::new(8.0, 8.0);
    style.spacing.button_padding = Vec2::new(12.0, 6.0);
    style.spacing.window_margin = Margin::same(12);

    let mut v = egui::Visuals::dark();
    v.panel_fill = BG_BASE;
    v.window_fill = BG_SIDEBAR;
    v.faint_bg_color = BG_CARD;
    v.extreme_bg_color = Color32::from_rgb(16, 16, 19);

    v.widgets.noninteractive.bg_fill = BG_CARD;
    v.widgets.noninteractive.bg_stroke = Stroke::new(1.0, BORDER_SUBTLE);
    v.widgets.noninteractive.fg_stroke = Stroke::new(1.0, TEXT_PRIMARY);
    v.widgets.noninteractive.corner_radius = CornerRadius::same(6);

    v.widgets.inactive.bg_fill = BG_CARD_ALT;
    v.widgets.inactive.bg_stroke = Stroke::new(1.0, BORDER_SUBTLE);
    v.widgets.inactive.fg_stroke = Stroke::new(1.0, TEXT_PRIMARY);
    v.widgets.inactive.corner_radius = CornerRadius::same(6);

    v.widgets.hovered.bg_fill = Color32::from_rgb(56, 56, 64);
    v.widgets.hovered.bg_stroke = Stroke::new(1.0, ACCENT_BLUE);
    v.widgets.hovered.fg_stroke = Stroke::new(1.0, Color32::WHITE);
    v.widgets.hovered.corner_radius = CornerRadius::same(6);

    v.widgets.active.bg_fill = ACCENT_BLUE_DIM;
    v.widgets.active.bg_stroke = Stroke::new(1.0, ACCENT_BLUE);
    v.widgets.active.fg_stroke = Stroke::new(1.0, Color32::WHITE);
    v.widgets.active.corner_radius = CornerRadius::same(6);

    v.selection.bg_fill = Color32::from_rgba_unmultiplied(76, 194, 255, 45);
    v.selection.stroke = Stroke::new(1.0, ACCENT_BLUE);

    style.visuals = v;
    ctx.set_style(style);
}

pub fn fluent_card(ui: &mut Ui, add_contents: impl FnOnce(&mut Ui)) {
    Frame::NONE
        .fill(BG_CARD)
        .stroke(Stroke::new(1.0, BORDER_SUBTLE))
        .corner_radius(CornerRadius::same(8))
        .inner_margin(Margin::same(14))
        .show(ui, add_contents);
}

pub fn kpi_card(
    ui: &mut Ui,
    title: &str,
    big_value: &str,
    subtitle: &str,
    progress: Option<f32>,
    accent: Color32,
    history: Option<&VecDeque<f32>>,
) {
    fluent_card(ui, |ui| {
        ui.set_min_width(180.0);
        ui.horizontal(|ui| {
            ui.label(egui::RichText::new(title).size(12.0).color(TEXT_SECONDARY));
        });
        ui.add_space(2.0);
        ui.label(egui::RichText::new(big_value).size(22.0).strong().color(TEXT_PRIMARY));
        ui.label(egui::RichText::new(subtitle).size(11.5).color(TEXT_SECONDARY));

        if let Some(p) = progress {
            ui.add_space(6.0);
            let bar_h = 5.0;
            let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), bar_h), Sense::hover());
            let painter = ui.painter();
            painter.rect_filled(rect, CornerRadius::same(3), BG_CARD_ALT);
            let fill_w = rect.width() * p.clamp(0.0, 1.0);
            if fill_w > 0.0 {
                let fill_rect = Rect::from_min_size(rect.min, Vec2::new(fill_w, bar_h));
                painter.rect_filled(fill_rect, CornerRadius::same(3), accent);
            }
        }

        if let Some(hist) = history {
            if hist.len() >= 2 {
                ui.add_space(6.0);
                let (rect, _) = ui.allocate_exact_size(Vec2::new(ui.available_width(), 28.0), Sense::hover());
                let painter = ui.painter();
                painter.rect_filled(rect, CornerRadius::same(4), Color32::from_rgb(28, 28, 33));
                let n = hist.len();
                let mut pts = Vec::with_capacity(n);
                for (i, &val) in hist.iter().enumerate() {
                    let x = rect.left() + (i as f32 / (n - 1) as f32) * rect.width();
                    let y = rect.bottom() - (val.clamp(0.0, 100.0) / 100.0) * (rect.height() - 4.0) - 2.0;
                    pts.push(Pos2::new(x, y));
                }
                painter.add(egui::Shape::line(pts, Stroke::new(1.5, accent)));
            }
        }
    });
}

pub fn draw_fft_visualizer(ui: &mut Ui, spectrum: &[f32], peaks: &[f32], height: f32) {
    let avail_w = ui.available_width().max(200.0);
    let (rect, _) = ui.allocate_exact_size(Vec2::new(avail_w, height), Sense::hover());
    let painter = ui.painter();
    painter.rect_filled(rect, CornerRadius::same(6), Color32::from_rgb(18, 18, 22));
    painter.rect_stroke(rect, CornerRadius::same(6), Stroke::new(1.0, BORDER_SUBTLE), egui::StrokeKind::Inside);

    let bands = spectrum.len().max(1);
    let pad = 8.0;
    let inner = rect.shrink(pad);
    let gap = if bands > 32 { 2.0 } else { 3.0 };
    let bar_w = ((inner.width() - (bands as f32 - 1.0) * gap) / bands as f32).max(2.0);

    for i in 0..bands {
        let val = spectrum[i].clamp(0.0, 1.0);
        let peak = peaks.get(i).copied().unwrap_or(val).clamp(0.0, 1.0);
        let bx = inner.left() + i as f32 * (bar_w + gap);
        let bh = val * inner.height();

        let bar_col = if val > 0.82 {
            STATUS_RED
        } else if val > 0.6 {
            STATUS_AMBER
        } else {
            ACCENT_BLUE
        };

        if bh > 1.0 {
            let bar_rect = Rect::from_min_size(
                Pos2::new(bx, inner.bottom() - bh),
                Vec2::new(bar_w, bh),
            );
            painter.rect_filled(bar_rect, CornerRadius::same(2), bar_col);
        }

        let py = (inner.bottom() - peak * inner.height()).clamp(inner.top(), inner.bottom() - 2.0);
        let peak_rect = Rect::from_min_size(Pos2::new(bx, py), Vec2::new(bar_w, 2.0));
        painter.rect_filled(peak_rect, CornerRadius::same(1), Color32::WHITE);
    }

    painter.text(
        Pos2::new(rect.left() + 10.0, rect.top() + 6.0),
        Align2::LEFT_TOP,
        "64-Band Real-Time FFT Spectrum",
        FontId::proportional(11.0),
        TEXT_SECONDARY,
    );
}

pub fn draw_vu_bar(ui: &mut Ui, label: &str, val: f32, peak: f32, accent: Color32) {
    ui.horizontal(|ui| {
        ui.allocate_ui_with_layout(
            Vec2::new(95.0, 18.0),
            egui::Layout::left_to_right(egui::Align::Center),
            |ui| {
                ui.label(egui::RichText::new(label).size(12.5).color(TEXT_PRIMARY));
            },
        );
        let avail = (ui.available_width() - 48.0).max(80.0);
        let (rect, _) = ui.allocate_exact_size(Vec2::new(avail, 12.0), Sense::hover());
        let painter = ui.painter();
        painter.rect_filled(rect, CornerRadius::same(4), Color32::from_rgb(20, 20, 25));

        let fill_w = rect.width() * val.clamp(0.0, 1.0);
        if fill_w > 1.0 {
            painter.rect_filled(
                Rect::from_min_size(rect.min, Vec2::new(fill_w, rect.height())),
                CornerRadius::same(4),
                accent,
            );
        }
        let px = rect.left() + rect.width() * peak.clamp(0.0, 1.0);
        painter.rect_filled(
            Rect::from_min_size(Pos2::new((px - 1.5).max(rect.left()), rect.top()), Vec2::new(3.0, rect.height())),
            CornerRadius::same(1),
            Color32::WHITE,
        );
        ui.label(egui::RichText::new(format!("{:.0}%", val * 100.0)).size(12.0).color(TEXT_SECONDARY));
    });
}
