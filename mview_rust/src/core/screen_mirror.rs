//! Screen Mirror Engine (Win32 GDI COLORONCOLOR StretchBlt + Otsu Threshold + Bayer 4x4 Dithering)

use windows::core::BOOL;
use windows::Win32::Foundation::{HWND, LPARAM, RECT};
use windows::Win32::Graphics::Gdi::{
    CreateCompatibleBitmap, CreateCompatibleDC, DeleteDC, DeleteObject, GetDC, GetDIBits,
    ReleaseDC, SelectObject, SetStretchBltMode, StretchBlt, BITMAPINFO, BITMAPINFOHEADER,
    BI_RGB, COLORONCOLOR, DIB_RGB_COLORS, SRCCOPY,
};
use windows::Win32::UI::WindowsAndMessaging::{
    EnumWindows, GetSystemMetrics, GetWindowRect, GetWindowTextW, IsIconic, IsWindowVisible,
    SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN, SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN,
};

#[derive(Debug, Clone)]
pub struct WindowInfo {
    pub hwnd_val: isize,
    pub title: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum MirrorMode {
    EntireScreen,
    SpecificWindow(isize),
    SpecificArea { x: i32, y: i32, w: i32, h: i32 },
}

// Centered Bayer 4x4 matrix (-0.5 .. +0.5) matching Python screen_mirror_engine.py
const BAYER_4X4: [[f32; 4]; 4] = [
    [0.0 / 16.0 - 0.5, 8.0 / 16.0 - 0.5, 2.0 / 16.0 - 0.5, 10.0 / 16.0 - 0.5],
    [12.0 / 16.0 - 0.5, 4.0 / 16.0 - 0.5, 14.0 / 16.0 - 0.5, 6.0 / 16.0 - 0.5],
    [3.0 / 16.0 - 0.5, 11.0 / 16.0 - 0.5, 1.0 / 16.0 - 0.5, 9.0 / 16.0 - 0.5],
    [15.0 / 16.0 - 0.5, 7.0 / 16.0 - 0.5, 13.0 / 16.0 - 0.5, 5.0 / 16.0 - 0.5],
];

pub fn list_visible_windows() -> Vec<WindowInfo> {
    let mut list: Vec<WindowInfo> = Vec::new();
    unsafe {
        let ptr = &mut list as *mut Vec<WindowInfo>;
        let _ = EnumWindows(Some(enum_win_cb), LPARAM(ptr as isize));
    }
    list.sort_by(|a, b| a.title.to_lowercase().cmp(&b.title.to_lowercase()));
    list
}

unsafe extern "system" fn enum_win_cb(hwnd: HWND, lparam: LPARAM) -> BOOL {
    if IsWindowVisible(hwnd).as_bool() && !IsIconic(hwnd).as_bool() {
        let mut rect = RECT::default();
        if GetWindowRect(hwnd, &mut rect).is_ok() {
            let w = rect.right - rect.left;
            let h = rect.bottom - rect.top;
            if w >= 80 && h >= 80 {
                let mut buf = [0u16; 256];
                let len = GetWindowTextW(hwnd, &mut buf);
                if len > 0 {
                    let title = String::from_utf16_lossy(&buf[..len as usize]);
                    let trimmed = title.trim();
                    if !trimmed.is_empty()
                        && trimmed != "Program Manager"
                        && trimmed != "Default IME"
                        && trimmed != "MSCTFIME UI"
                    {
                        let list = &mut *(lparam.0 as *mut Vec<WindowInfo>);
                        list.push(WindowInfo {
                            hwnd_val: hwnd.0 as isize,
                            title: trimmed.to_string(),
                        });
                    }
                }
            }
        }
    }
    BOOL(1)
}

/// Captures screen/window/area and returns a 128x64 1-bit pixel buffer (true = white).
pub fn capture_oled_frame(mode: &MirrorMode, use_dither: bool) -> [bool; 128 * 64] {
    let mut out = [false; 128 * 64];

    unsafe {
        let vx = GetSystemMetrics(SM_XVIRTUALSCREEN);
        let vy = GetSystemMetrics(SM_YVIRTUALSCREEN);
        let vw = GetSystemMetrics(SM_CXVIRTUALSCREEN).max(1);
        let vh = GetSystemMetrics(SM_CYVIRTUALSCREEN).max(1);

        let (sx, sy, sw, sh) = match mode {
            MirrorMode::EntireScreen => (vx, vy, vw, vh),
            MirrorMode::SpecificWindow(hwnd_val) => {
                let hwnd = HWND(*hwnd_val as *mut _);
                let mut rect = RECT::default();
                if !IsIconic(hwnd).as_bool() && GetWindowRect(hwnd, &mut rect).is_ok() {
                    let w = (rect.right - rect.left).max(10);
                    let h = (rect.bottom - rect.top).max(10);
                    (rect.left, rect.top, w, h)
                } else {
                    (vx, vy, vw, vh)
                }
            }
            MirrorMode::SpecificArea { x, y, w, h } => (*x, *y, (*w).max(10), (*h).max(10)),
        };

        let hdc_screen = GetDC(None);
        if hdc_screen.is_invalid() {
            return out;
        }
        let hdc_mem = CreateCompatibleDC(Some(hdc_screen));
        let hbm = CreateCompatibleBitmap(hdc_screen, 128, 64);
        let old_obj = SelectObject(hdc_mem, hbm.into());

        // COLORONCOLOR preserves crisp UI edges & text (same as Python engine)
        SetStretchBltMode(hdc_mem, COLORONCOLOR);
        let _ = StretchBlt(
            hdc_mem,
            0,
            0,
            128,
            64,
            Some(hdc_screen),
            sx,
            sy,
            sw,
            sh,
            SRCCOPY,
        );

        let mut bmi = BITMAPINFO {
            bmiHeader: BITMAPINFOHEADER {
                biSize: std::mem::size_of::<BITMAPINFOHEADER>() as u32,
                biWidth: 128,
                biHeight: -64, // top-down
                biPlanes: 1,
                biBitCount: 32,
                biCompression: BI_RGB.0,
                ..Default::default()
            },
            ..Default::default()
        };

        let mut pixels = vec![0u8; 128 * 64 * 4];
        let _ = GetDIBits(
            hdc_mem,
            hbm,
            0,
            64,
            Some(pixels.as_mut_ptr() as *mut _),
            &mut bmi,
            DIB_RGB_COLORS,
        );

        SelectObject(hdc_mem, old_obj);
        let _ = DeleteObject(hbm.into());
        let _ = DeleteDC(hdc_mem);
        ReleaseDC(None, hdc_screen);

        // Convert BGRA -> Luminance (ITU-R BT.601)
        let mut luma = [0u8; 128 * 64];
        for i in 0..(128 * 64) {
            let b = pixels[i * 4] as u32;
            let g = pixels[i * 4 + 1] as u32;
            let r = pixels[i * 4 + 2] as u32;
            luma[i] = ((r * 77 + g * 150 + b * 29) >> 8) as u8;
        }

        // Otsu dynamic thresholding FIRST, then optional Bayer 4x4 offset around threshold
        let thresh = otsu_threshold(&luma) as f32;
        if use_dither {
            for y in 0..64 {
                for x in 0..128 {
                    let idx = y * 128 + x;
                    let bayer_offset = BAYER_4X4[y & 3][x & 3] * 48.0;
                    out[idx] = (luma[idx] as f32 + bayer_offset) > thresh;
                }
            }
        } else {
            let t = thresh as u8;
            for i in 0..(128 * 64) {
                out[i] = luma[i] > t;
            }
        }
    }

    out
}

fn otsu_threshold(luma: &[u8; 128 * 64]) -> u8 {
    let mut hist = [0u32; 256];
    for &v in luma {
        hist[v as usize] += 1;
    }
    let total = (128 * 64) as f64;
    let mut sum = 0.0f64;
    for (i, &c) in hist.iter().enumerate() {
        sum += i as f64 * c as f64;
    }

    let mut sum_b = 0.0f64;
    let mut w_b = 0.0f64;
    let mut max_var = 0.0f64;
    let mut best = 128u8;

    for (t, &c) in hist.iter().enumerate() {
        w_b += c as f64;
        if w_b == 0.0 {
            continue;
        }
        let w_f = total - w_b;
        if w_f == 0.0 {
            break;
        }
        sum_b += t as f64 * c as f64;
        let m_b = sum_b / w_b;
        let m_f = (sum - sum_b) / w_f;
        let var_between = w_b * w_f * (m_b - m_f) * (m_b - m_f);
        if var_between > max_var {
            max_var = var_between;
            best = t as u8;
        }
    }
    best
}
