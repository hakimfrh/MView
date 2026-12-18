//! Hardware & System Performance Monitor
//! Polls CPU, RAM, Disk, Network, Battery, Ping, Uptime, and Active Window on a background thread.

use std::collections::VecDeque;
use std::net::{SocketAddr, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};

use chrono::Local;
use parking_lot::RwLock;
use sysinfo::{Disks, Networks, System};
use windows::Win32::System::Power::{GetSystemPowerStatus, SYSTEM_POWER_STATUS};
use windows::Win32::UI::WindowsAndMessaging::{GetForegroundWindow, GetWindowTextW};

#[derive(Debug, Clone)]
pub struct HardwareSnapshot {
    pub cpu_percent: f32,
    pub cpu_freq_mhz: u64,
    pub cpu_cores: usize,
    pub ram_percent: f32,
    pub ram_used_gb: f32,
    pub ram_total_gb: f32,
    pub gpu_percent: f32,
    pub disk_percent: f32,
    pub disk_read_mb: f32,
    pub disk_write_mb: f32,
    pub net_down_kbs: f32,
    pub net_up_kbs: f32,
    pub net_down_str: String,
    pub net_up_str: String,
    pub ping_ms: u32,
    pub uptime_str: String,
    pub time_str: String,
    pub time_hm_str: String,
    pub date_str: String,
    pub day_str: String,
    pub bat_pc_percent: u8,
    pub bat_pc_charging: bool,
    pub bat_esp_percent: u8,
    pub active_window: String,
    pub cpu_history: VecDeque<f32>,
    pub ram_history: VecDeque<f32>,
    pub net_down_history: VecDeque<f32>,
    pub net_up_history: VecDeque<f32>,
}

impl Default for HardwareSnapshot {
    fn default() -> Self {
        Self {
            cpu_percent: 0.0,
            cpu_freq_mhz: 0,
            cpu_cores: 1,
            ram_percent: 0.0,
            ram_used_gb: 0.0,
            ram_total_gb: 0.0,
            gpu_percent: 0.0,
            disk_percent: 0.0,
            disk_read_mb: 0.0,
            disk_write_mb: 0.0,
            net_down_kbs: 0.0,
            net_up_kbs: 0.0,
            net_down_str: "0K".to_string(),
            net_up_str: "0K".to_string(),
            ping_ms: 0,
            uptime_str: "00:00:00".to_string(),
            time_str: "00:00:00".to_string(),
            time_hm_str: "00:00".to_string(),
            date_str: "01/01/2026".to_string(),
            day_str: "MON".to_string(),
            bat_pc_percent: 100,
            bat_pc_charging: true,
            bat_esp_percent: 0,
            active_window: String::new(),
            cpu_history: VecDeque::from(vec![0.0; 64]),
            ram_history: VecDeque::from(vec![0.0; 64]),
            net_down_history: VecDeque::from(vec![0.0; 64]),
            net_up_history: VecDeque::from(vec![0.0; 64]),
        }
    }
}

pub struct HardwareMonitor {
    snapshot: Arc<RwLock<HardwareSnapshot>>,
    running: Arc<AtomicBool>,
}

impl HardwareMonitor {
    pub fn start() -> Self {
        let snapshot = Arc::new(RwLock::new(HardwareSnapshot::default()));
        let running = Arc::new(AtomicBool::new(true));

        let snap_clone = snapshot.clone();
        let run_clone = running.clone();

        thread::spawn(move || {
            let mut sys = System::new_all();
            let mut disks = Disks::new_with_refreshed_list();
            let mut networks = Networks::new_with_refreshed_list();
            let mut last_net_time = Instant::now();
            let mut last_ping_time = Instant::now() - Duration::from_secs(10);
            let mut cached_ping_ms: u32 = 0;

            while run_clone.load(Ordering::Relaxed) {
                sys.refresh_cpu_all();
                sys.refresh_memory();
                disks.refresh(true);
                networks.refresh(true);

                let cpu_percent = sys.global_cpu_usage();
                let cpu_cores = sys.cpus().len().max(1);
                let cpu_freq_mhz = sys.cpus().first().map(|c| c.frequency()).unwrap_or(0);

                let ram_total = sys.total_memory() as f64;
                let ram_used = sys.used_memory() as f64;
                let ram_total_gb = (ram_total / 1_073_741_824.0) as f32;
                let ram_used_gb = (ram_used / 1_073_741_824.0) as f32;
                let ram_percent = if ram_total > 0.0 {
                    ((ram_used / ram_total) * 100.0) as f32
                } else {
                    0.0
                };

                // Disk C: or first available disk
                let mut disk_percent = 0.0f32;
                for d in disks.list() {
                    let mp = d.mount_point().to_string_lossy().to_uppercase();
                    if mp.starts_with("C:") || disk_percent == 0.0 {
                        let total = d.total_space() as f64;
                        let avail = d.available_space() as f64;
                        if total > 0.0 {
                            disk_percent = (((total - avail) / total) * 100.0) as f32;
                        }
                        if mp.starts_with("C:") {
                            break;
                        }
                    }
                }

                // Network throughput
                let dt = last_net_time.elapsed().as_secs_f32().max(0.1);
                last_net_time = Instant::now();
                let mut rx_bytes = 0u64;
                let mut tx_bytes = 0u64;
                for (_name, net) in networks.list() {
                    rx_bytes += net.received();
                    tx_bytes += net.transmitted();
                }
                let net_down_kbs = (rx_bytes as f32 / 1024.0) / dt;
                let net_up_kbs = (tx_bytes as f32 / 1024.0) / dt;

                // TCP Ping every 4 seconds
                if last_ping_time.elapsed() >= Duration::from_secs(4) {
                    last_ping_time = Instant::now();
                    let addr: SocketAddr = "8.8.8.8:53".parse().unwrap();
                    let t0 = Instant::now();
                    if TcpStream::connect_timeout(&addr, Duration::from_millis(600)).is_ok() {
                        cached_ping_ms = t0.elapsed().as_millis() as u32;
                    }
                }

                // Uptime
                let up_secs = System::uptime();
                let hrs = up_secs / 3600;
                let mins = (up_secs % 3600) / 60;
                let secs = up_secs % 60;
                let uptime_str = format!("{:02}:{:02}:{:02}", hrs, mins, secs);

                // Clock
                let now = Local::now();
                let time_str = now.format("%H:%M:%S").to_string();
                let time_hm_str = now.format("%H:%M").to_string();
                let date_str = now.format("%d/%m/%Y").to_string();
                let day_str = now.format("%a").to_string().to_uppercase();

                // Battery via Win32 GetSystemPowerStatus
                let (bat_pc_percent, bat_pc_charging) = unsafe {
                    let mut pwr = SYSTEM_POWER_STATUS::default();
                    if GetSystemPowerStatus(&mut pwr).is_ok() {
                        let pct = if pwr.BatteryLifePercent <= 100 {
                            pwr.BatteryLifePercent
                        } else {
                            100
                        };
                        let charging = pwr.ACLineStatus == 1;
                        (pct, charging)
                    } else {
                        (100, true)
                    }
                };

                // Active window title
                let active_window = unsafe {
                    let hwnd = GetForegroundWindow();
                    if !hwnd.0.is_null() {
                        let mut buf = [0u16; 256];
                        let len = GetWindowTextW(hwnd, &mut buf);
                        if len > 0 {
                            String::from_utf16_lossy(&buf[..len as usize])
                        } else {
                            String::new()
                        }
                    } else {
                        String::new()
                    }
                };

                {
                    let mut w = snap_clone.write();
                    w.cpu_percent = cpu_percent;
                    w.cpu_freq_mhz = cpu_freq_mhz;
                    w.cpu_cores = cpu_cores;
                    w.ram_percent = ram_percent;
                    w.ram_used_gb = ram_used_gb;
                    w.ram_total_gb = ram_total_gb;
                    w.disk_percent = disk_percent;
                    w.net_down_kbs = net_down_kbs;
                    w.net_up_kbs = net_up_kbs;
                    w.net_down_str = format_speed(net_down_kbs);
                    w.net_up_str = format_speed(net_up_kbs);
                    w.ping_ms = cached_ping_ms;
                    w.uptime_str = uptime_str;
                    w.time_str = time_str;
                    w.time_hm_str = time_hm_str;
                    w.date_str = date_str;
                    w.day_str = day_str;
                    w.bat_pc_percent = bat_pc_percent;
                    w.bat_pc_charging = bat_pc_charging;
                    w.active_window = active_window;

                    push_hist(&mut w.cpu_history, cpu_percent);
                    push_hist(&mut w.ram_history, ram_percent);
                    push_hist(&mut w.net_down_history, (net_down_kbs / 100.0).min(100.0));
                    push_hist(&mut w.net_up_history, (net_up_kbs / 100.0).min(100.0));
                }

                thread::sleep(Duration::from_millis(500));
            }
        });

        Self { snapshot, running }
    }

    pub fn snapshot(&self) -> HardwareSnapshot {
        self.snapshot.read().clone()
    }

    pub fn set_esp_battery(&self, pct: u8) {
        self.snapshot.write().bat_esp_percent = pct.min(100);
    }
}

impl Drop for HardwareMonitor {
    fn drop(&mut self) {
        self.running.store(false, Ordering::SeqCst);
    }
}

fn push_hist(q: &mut VecDeque<f32>, val: f32) {
    if q.len() >= 64 {
        q.pop_front();
    }
    q.push_back(val);
}

fn format_speed(kbs: f32) -> String {
    if kbs >= 1024.0 {
        format!("{:.1}M", kbs / 1024.0)
    } else {
        format!("{:.0}K", kbs)
    }
}
