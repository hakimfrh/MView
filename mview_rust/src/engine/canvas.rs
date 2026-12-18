//! 128x64 Monochrome OLED Canvas & SSD1306/SH1106 Page Buffer Converter

use egui::{Color32, ColorImage};

use crate::engine::font5x7::get_glyph;
use crate::engine::icons::get_icon_bitmap;

pub const OLED_W: usize = 128;
pub const OLED_H: usize = 64;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OledGlow {
    Cyan,
    Amber,
    White,
    Green,
}

impl OledGlow {
    pub fn from_str(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "amber" | "orange" => OledGlow::Amber,
            "white" | "pure white" => OledGlow::White,
            "green" | "matrix green" => OledGlow::Green,
            _ => OledGlow::Cyan,
        }
    }

    pub fn as_str(&self) -> &'static str {
        match self {
            OledGlow::Cyan => "Cyan",
            OledGlow::Amber => "Amber",
            OledGlow::White => "White",
            OledGlow::Green => "Green",
        }
    }

    pub fn color(&self) -> Color32 {
        match self {
            OledGlow::Cyan => Color32::from_rgb(0, 235, 255),
            OledGlow::Amber => Color32::from_rgb(255, 175, 0),
            OledGlow::White => Color32::from_rgb(240, 248, 255),
            OledGlow::Green => Color32::from_rgb(50, 255, 110),
        }
    }
}

#[derive(Clone)]
pub struct OledCanvas {
    pub pixels: [bool; OLED_W * OLED_H],
}

impl Default for OledCanvas {
    fn default() -> Self {
        Self::new()
    }
}

impl OledCanvas {
    pub fn new() -> Self {
        Self {
            pixels: [false; OLED_W * OLED_H],
        }
    }

    pub fn clear(&mut self) {
        self.pixels.fill(false);
    }

    #[inline]
    pub fn set_pixel(&mut self, x: i32, y: i32, on: bool) {
        if x >= 0 && x < OLED_W as i32 && y >= 0 && y < OLED_H as i32 {
            self.pixels[y as usize * OLED_W + x as usize] = on;
        }
    }

    #[inline]
    pub fn get_pixel(&self, x: i32, y: i32) -> bool {
        if x >= 0 && x < OLED_W as i32 && y >= 0 && y < OLED_H as i32 {
            self.pixels[y as usize * OLED_W + x as usize]
        } else {
            false
        }
    }

    #[inline]
    pub fn invert_pixel(&mut self, x: i32, y: i32) {
        if x >= 0 && x < OLED_W as i32 && y >= 0 && y < OLED_H as i32 {
            let idx = y as usize * OLED_W + x as usize;
            self.pixels[idx] = !self.pixels[idx];
        }
    }

    pub fn draw_line(&mut self, mut x0: i32, mut y0: i32, x1: i32, y1: i32, on: bool) {
        let dx = (x1 - x0).abs();
        let sx = if x0 < x1 { 1 } else { -1 };
        let dy = -(y1 - y0).abs();
        let sy = if y0 < y1 { 1 } else { -1 };
        let mut err = dx + dy;

        loop {
            self.set_pixel(x0, y0, on);
            if x0 == x1 && y0 == y1 {
                break;
            }
            let e2 = 2 * err;
            if e2 >= dy {
                err += dy;
                x0 += sx;
            }
            if e2 <= dx {
                err += dx;
                y0 += sy;
            }
        }
    }

    pub fn draw_rect(&mut self, x: i32, y: i32, w: i32, h: i32, on: bool) {
        if w <= 0 || h <= 0 {
            return;
        }
        let x2 = x + w - 1;
        let y2 = y + h - 1;
        for px in x..=x2 {
            self.set_pixel(px, y, on);
            self.set_pixel(px, y2, on);
        }
        for py in y..=y2 {
            self.set_pixel(x, py, on);
            self.set_pixel(x2, py, on);
        }
    }

    pub fn fill_rect(&mut self, x: i32, y: i32, w: i32, h: i32, on: bool) {
        if w <= 0 || h <= 0 {
            return;
        }
        for py in y..(y + h) {
            for px in x..(x + w) {
                self.set_pixel(px, py, on);
            }
        }
    }

    pub fn invert_rect(&mut self, x: i32, y: i32, w: i32, h: i32) {
        if w <= 0 || h <= 0 {
            return;
        }
        for py in y..(y + h) {
            for px in x..(x + w) {
                self.invert_pixel(px, py);
            }
        }
    }

    pub fn draw_icon(&mut self, name: &str, x: i32, y: i32) {
        let bmp = get_icon_bitmap(name);
        for (ry, row) in bmp.iter().enumerate() {
            for (rx, ch) in row.chars().enumerate() {
                if ch == '#' {
                    self.set_pixel(x + rx as i32, y + ry as i32, true);
                }
            }
        }
    }

    pub fn measure_text_width(text: &str, scale: i32) -> i32 {
        let s = scale.max(1);
        if text.is_empty() {
            return 0;
        }
        (text.chars().count() as i32 * 6 - 1) * s
    }

    pub fn draw_text(&mut self, text: &str, x: i32, y: i32, scale: i32, on: bool) {
        let s = scale.max(1);
        let mut cursor_x = x;
        for ch in text.chars() {
            let glyph = get_glyph(ch);
            for (col_idx, &col_byte) in glyph.iter().enumerate() {
                for row_idx in 0..7 {
                    if (col_byte >> row_idx) & 1 == 1 {
                        for dy in 0..s {
                            for dx in 0..s {
                                self.set_pixel(
                                    cursor_x + (col_idx as i32) * s + dx,
                                    y + (row_idx as i32) * s + dy,
                                    on,
                                );
                            }
                        }
                    }
                }
            }
            cursor_x += 6 * s;
        }
    }

    /// Converts 128x64 monochrome pixels into 1024-byte SSD1306/SH1106 vertical page buffer.
    pub fn to_ssd1306_buffer(&self) -> [u8; 1024] {
        let mut buf = [0u8; 1024];
        for page in 0..8 {
            for x in 0..OLED_W {
                let mut byte = 0u8;
                for bit in 0..8 {
                    let y = page * 8 + bit;
                    if self.pixels[y * OLED_W + x] {
                        byte |= 1 << bit;
                    }
                }
                buf[page * OLED_W + x] = byte;
            }
        }
        buf
    }

    /// Converts 128x64 pixels to an egui ColorImage for crisp UI & Floating HUD rendering.
    pub fn to_color_image(&self, glow: OledGlow) -> ColorImage {
        let on_col = glow.color();
        let off_col = Color32::from_rgb(8, 10, 14);
        let mut pixels = Vec::with_capacity(OLED_W * OLED_H);
        for &p in &self.pixels {
            pixels.push(if p { on_col } else { off_col });
        }
        ColorImage {
            size: [OLED_W, OLED_H],
            pixels,
        }
    }
}
