//! Device Communication Module
//! Dual-mode transport:
//! 1. Direct Windows Bluetooth Classic RFCOMM (AF_BTH) - select paired Bluetooth devices directly
//! 2. Serial COM Port (USB / Virtual COM) - select COM port & baud rate with friendly names
//! 3. Virtual Simulation mode

use std::collections::HashMap;
use std::io::{Read, Write};
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicU64, AtomicUsize, Ordering};
use std::sync::Arc;
use std::thread;
use std::time::{Duration, Instant};

use crossbeam_channel::{bounded, unbounded, Receiver, Sender};
use parking_lot::{Mutex, RwLock};
use serialport::{SerialPort, SerialPortType};
use windows::core::GUID;
use windows::Win32::Devices::Bluetooth::{
    BluetoothFindDeviceClose, BluetoothFindFirstDevice, BluetoothFindNextDevice,
    BLUETOOTH_DEVICE_INFO, BLUETOOTH_DEVICE_SEARCH_PARAMS,
};
use windows::Win32::Networking::WinSock::{
    closesocket, connect, recv, send, setsockopt, socket, WSAStartup, INVALID_SOCKET,
    SOCKADDR, SOCKET, SOCKET_ERROR, SOCK_STREAM, SOL_SOCKET, SO_RCVTIMEO, SO_SNDTIMEO, WSADATA,
};

const AF_BTH: u16 = 32;

use crate::core::protocol::{build_frame_packet, build_response, parse_esp32_message, Esp32Event, PAYLOAD_SIZE};

const BTHPROTO_RFCOMM: i32 = 3;
// Standard Bluetooth Serial Port Profile (SPP) UUID: 00001101-0000-1000-8000-00805F9B34FB
const SPP_SERVICE_UUID: GUID = GUID::from_u128(0x00001101_0000_1000_8000_00805F9B34FB);

#[repr(C, packed(1))]
struct SockAddrBth {
    address_family: u16,
    bt_addr: u64,
    service_class_id: GUID,
    port: u32,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CommState {
    Disconnected,
    Connecting,
    Connected,
    Simulating,
}

impl CommState {
    pub fn as_str(&self) -> &'static str {
        match self {
            CommState::Disconnected => "Disconnected",
            CommState::Connecting => "Connecting...",
            CommState::Connected => "Connected",
            CommState::Simulating => "Simulating (Virtual)",
        }
    }
}

#[derive(Debug, Clone)]
pub struct BtDeviceInfo {
    pub name: String,
    pub mac_u64: u64,
    pub mac_str: String,
    pub connected: bool,
    pub remembered: bool,
    pub authenticated: bool,
    pub is_mview: bool,
}

#[derive(Debug, Clone)]
pub struct SerialPortInfo {
    pub port_name: String,
    pub display_name: String,
    pub port_type_label: String,
    pub manufacturer: String,
    pub product: String,
    pub serial_number: String,
    pub vid_pid: String,
    pub is_bluetooth: bool,
    pub is_usb_esp: bool,
    pub is_mview: bool,
}

#[derive(Debug, Clone)]
pub enum ConnectTarget {
    BluetoothRfcomm { mac_u64: u64, name: String },
    SerialCom { port_name: String, baud_rate: u32 },
}

pub struct DeviceComm {
    state: Arc<RwLock<CommState>>,
    active_target: Arc<RwLock<String>>,
    last_error: Arc<RwLock<String>>,

    target_fps: Arc<AtomicU32>,
    compression_enabled: Arc<AtomicBool>,
    running: Arc<AtomicBool>,

    // Metrics
    fps_actual: Arc<Mutex<f32>>,
    total_frames_sent: Arc<AtomicU64>,
    dropped_frames: Arc<AtomicU64>,
    last_compressed_size: Arc<AtomicUsize>,

    // Channels
    frame_tx: Mutex<Option<Sender<[u8; PAYLOAD_SIZE]>>>,
    cmd_tx: Mutex<Option<Sender<Vec<u8>>>>,
    event_tx: Sender<Esp32Event>,
    event_rx: Receiver<Esp32Event>,
}

impl DeviceComm {
    pub fn new(target_fps: u32) -> Self {
        let (event_tx, event_rx) = unbounded();
        Self {
            state: Arc::new(RwLock::new(CommState::Disconnected)),
            active_target: Arc::new(RwLock::new(String::new())),
            last_error: Arc::new(RwLock::new(String::new())),
            target_fps: Arc::new(AtomicU32::new(target_fps.clamp(5, 60))),
            compression_enabled: Arc::new(AtomicBool::new(true)),
            running: Arc::new(AtomicBool::new(false)),
            fps_actual: Arc::new(Mutex::new(0.0)),
            total_frames_sent: Arc::new(AtomicU64::new(0)),
            dropped_frames: Arc::new(AtomicU64::new(0)),
            last_compressed_size: Arc::new(AtomicUsize::new(1024)),
            frame_tx: Mutex::new(None),
            cmd_tx: Mutex::new(None),
            event_tx,
            event_rx,
        }
    }

    pub fn state(&self) -> CommState {
        *self.state.read()
    }

    pub fn active_target(&self) -> String {
        self.active_target.read().clone()
    }

    pub fn last_error(&self) -> String {
        self.last_error.read().clone()
    }

    pub fn fps_actual(&self) -> f32 {
        *self.fps_actual.lock()
    }

    pub fn total_frames_sent(&self) -> u64 {
        self.total_frames_sent.load(Ordering::Relaxed)
    }

    pub fn dropped_frames(&self) -> u64 {
        self.dropped_frames.load(Ordering::Relaxed)
    }

    pub fn last_compressed_size(&self) -> usize {
        self.last_compressed_size.load(Ordering::Relaxed)
    }

    pub fn set_target_fps(&self, fps: u32) {
        self.target_fps.store(fps.clamp(5, 60), Ordering::Relaxed);
    }

    pub fn set_compression(&self, enabled: bool) {
        self.compression_enabled.store(enabled, Ordering::Relaxed);
    }

    pub fn try_recv_event(&self) -> Option<Esp32Event> {
        self.event_rx.try_recv().ok()
    }

    /// Lists paired/discovered Windows Bluetooth Classic devices via Win32 Bluetooth API.
    pub fn list_bluetooth_devices(scan_inquiry: bool) -> Vec<BtDeviceInfo> {
        let mut devices = Vec::new();
        unsafe {
            let params = BLUETOOTH_DEVICE_SEARCH_PARAMS {
                dwSize: std::mem::size_of::<BLUETOOTH_DEVICE_SEARCH_PARAMS>() as u32,
                fReturnAuthenticated: true.into(),
                fReturnRemembered: true.into(),
                fReturnUnknown: scan_inquiry.into(),
                fReturnConnected: true.into(),
                fIssueInquiry: scan_inquiry.into(),
                cTimeoutMultiplier: if scan_inquiry { 3 } else { 0 },
                hRadio: Default::default(),
            };

            let mut info = BLUETOOTH_DEVICE_INFO {
                dwSize: std::mem::size_of::<BLUETOOTH_DEVICE_INFO>() as u32,
                ..Default::default()
            };

            if let Ok(handle) = BluetoothFindFirstDevice(&params, &mut info) {
                loop {
                    let mac_u64 = info.Address.Anonymous.ullLong;
                    let b = info.Address.Anonymous.rgBytes;
                    let mac_str = format!(
                        "{:02X}:{:02X}:{:02X}:{:02X}:{:02X}:{:02X}",
                        b[5], b[4], b[3], b[2], b[1], b[0]
                    );

                    let name_len = info
                        .szName
                        .iter()
                        .position(|&c| c == 0)
                        .unwrap_or(info.szName.len());
                    let name = String::from_utf16_lossy(&info.szName[..name_len])
                        .trim()
                        .to_string();
                    let display_name = if name.is_empty() {
                        mac_str.clone()
                    } else {
                        name
                    };

                    let lower = display_name.to_lowercase();
                    let is_mview = lower.contains("mview") || lower.contains("esp32");

                    devices.push(BtDeviceInfo {
                        name: display_name,
                        mac_u64,
                        mac_str,
                        connected: info.fConnected.as_bool(),
                        remembered: info.fRemembered.as_bool(),
                        authenticated: info.fAuthenticated.as_bool(),
                        is_mview,
                    });

                    info = BLUETOOTH_DEVICE_INFO {
                        dwSize: std::mem::size_of::<BLUETOOTH_DEVICE_INFO>() as u32,
                        ..Default::default()
                    };
                    if BluetoothFindNextDevice(handle, &mut info).is_err() {
                        break;
                    }
                }
                let _ = BluetoothFindDeviceClose(handle);
            }
        }

        // Sort MView / ESP32 devices first, then connected, then alphabetical
        devices.sort_by(|a, b| {
            b.is_mview
                .cmp(&a.is_mview)
                .then(b.connected.cmp(&a.connected))
                .then(a.name.cmp(&b.name))
        });
        devices
    }

    /// Lists all Windows Serial COM ports with friendly names & Bluetooth MAC resolution.
    pub fn list_serial_ports() -> Vec<SerialPortInfo> {
        let bt_list = Self::list_bluetooth_devices(false);
        let mut mac_map: HashMap<String, String> = HashMap::new();
        for d in bt_list {
            let compact = d.mac_str.replace(':', "").to_uppercase();
            mac_map.insert(compact, d.name);
        }

        let mut ports = Vec::new();
        if let Ok(available) = serialport::available_ports() {
            for p in available {
                let port_name = p.port_name.clone();
                let mut is_bluetooth = false;
                let mut is_usb_esp = false;
                let mut is_mview = false;
                let mut friendly;
                let mut port_type_label = "Serial Port".to_string();
                let mut manufacturer = "-".to_string();
                let mut product = "-".to_string();
                let mut serial_number = "-".to_string();
                let mut vid_pid = "-".to_string();

                match &p.port_type {
                    SerialPortType::UsbPort(usb) => {
                        port_type_label = "USB Serial".to_string();
                        let prod = usb.product.as_deref().unwrap_or("");
                        let mfg = usb.manufacturer.as_deref().unwrap_or("");
                        if !mfg.is_empty() {
                            manufacturer = mfg.to_string();
                        }
                        if !prod.is_empty() {
                            product = prod.to_string();
                        }
                        if let Some(sn) = &usb.serial_number {
                            if !sn.is_empty() {
                                serial_number = sn.clone();
                            }
                        }
                        vid_pid = format!("{:04X}:{:04X}", usb.vid, usb.pid);
                        let combined = format!("{} {}", prod, mfg).to_lowercase();
                        is_usb_esp = combined.contains("ch340")
                            || combined.contains("cp210")
                            || combined.contains("uart")
                            || combined.contains("esp32")
                            || combined.contains("serial");
                        friendly = if !prod.is_empty() {
                            prod.to_string()
                        } else if !mfg.is_empty() {
                            mfg.to_string()
                        } else {
                            "USB Serial Device".to_string()
                        };
                    }
                    SerialPortType::BluetoothPort => {
                        port_type_label = "Bluetooth Virtual COM".to_string();
                        is_bluetooth = true;
                        friendly = "Bluetooth Serial".to_string();
                    }
                    SerialPortType::PciPort => {
                        port_type_label = "PCI Serial".to_string();
                        friendly = "PCI Serial Port".to_string();
                    }
                    _ => {
                        friendly = "Serial Port".to_string();
                    }
                }

                // Try to match any BT device name if BluetoothPort
                if is_bluetooth {
                    // If only one MView BT device exists or generic match
                    for name in mac_map.values() {
                        if name.to_lowercase().contains("mview") {
                            is_mview = true;
                            friendly = format!("{} (Bluetooth COM)", name);
                            break;
                        }
                    }
                }

                let display_name = if is_mview {
                    format!("{} - {} [MView]", port_name, friendly)
                } else if is_usb_esp {
                    format!("{} - {} [ESP/USB]", port_name, friendly)
                } else {
                    format!("{} - {}", port_name, friendly)
                };

                ports.push(SerialPortInfo {
                    port_name,
                    display_name,
                    port_type_label,
                    manufacturer,
                    product,
                    serial_number,
                    vid_pid,
                    is_bluetooth,
                    is_usb_esp,
                    is_mview,
                });
            }
        }

        ports.sort_by(|a, b| {
            b.is_mview
                .cmp(&a.is_mview)
                .then(b.is_usb_esp.cmp(&a.is_usb_esp))
                .then(a.port_name.cmp(&b.port_name))
        });
        ports
    }

    pub fn disconnect(&self) {
        self.running.store(false, Ordering::SeqCst);
        *self.frame_tx.lock() = None;
        *self.cmd_tx.lock() = None;
        *self.state.write() = CommState::Disconnected;
        *self.fps_actual.lock() = 0.0;
    }

    pub fn start_simulation(&self) {
        self.disconnect();
        *self.last_error.write() = String::new();
        *self.active_target.write() = "Virtual Simulator".to_string();
        *self.state.write() = CommState::Simulating;
        self.running.store(true, Ordering::SeqCst);

        let (ftx, frx) = bounded::<[u8; PAYLOAD_SIZE]>(1);
        let (ctx, _crx) = unbounded::<Vec<u8>>();
        *self.frame_tx.lock() = Some(ftx);
        *self.cmd_tx.lock() = Some(ctx);

        let running = self.running.clone();
        let target_fps = self.target_fps.clone();
        let compression = self.compression_enabled.clone();
        let fps_actual = self.fps_actual.clone();
        let total_sent = self.total_frames_sent.clone();
        let last_comp = self.last_compressed_size.clone();
        let state = self.state.clone();

        thread::spawn(move || {
            let mut counter = 0u32;
            let mut timer = Instant::now();
            while running.load(Ordering::Relaxed) {
                if let Ok(buf) = frx.recv_timeout(Duration::from_millis(100)) {
                    let (_, comp_len) =
                        build_frame_packet(&buf, compression.load(Ordering::Relaxed));
                    last_comp.store(comp_len, Ordering::Relaxed);
                    total_sent.fetch_add(1, Ordering::Relaxed);
                    counter += 1;

                    let elapsed = timer.elapsed().as_secs_f32();
                    if elapsed >= 1.0 {
                        *fps_actual.lock() = counter as f32 / elapsed;
                        counter = 0;
                        timer = Instant::now();
                    }
                    let fps = target_fps.load(Ordering::Relaxed).max(5);
                    thread::sleep(Duration::from_millis((1000 / fps) as u64));
                }
            }
            if *state.read() == CommState::Simulating {
                *state.write() = CommState::Disconnected;
            }
        });
    }

    pub fn connect(&self, target: ConnectTarget) {
        self.disconnect();
        *self.last_error.write() = String::new();
        *self.state.write() = CommState::Connecting;
        self.running.store(true, Ordering::SeqCst);

        let target_label = match &target {
            ConnectTarget::BluetoothRfcomm { name, .. } => format!("BT: {}", name),
            ConnectTarget::SerialCom { port_name, baud_rate } => {
                format!("{} @ {}", port_name, baud_rate)
            }
        };
        *self.active_target.write() = target_label;

        let (ftx, frx) = bounded::<[u8; PAYLOAD_SIZE]>(1);
        let (ctx, crx) = unbounded::<Vec<u8>>();
        *self.frame_tx.lock() = Some(ftx);
        *self.cmd_tx.lock() = Some(ctx);

        let running = self.running.clone();
        let state = self.state.clone();
        let last_error = self.last_error.clone();
        let target_fps = self.target_fps.clone();
        let compression = self.compression_enabled.clone();
        let fps_actual = self.fps_actual.clone();
        let total_sent = self.total_frames_sent.clone();
        let last_comp = self.last_compressed_size.clone();
        let event_tx = self.event_tx.clone();

        thread::spawn(move || {
            match target {
                ConnectTarget::BluetoothRfcomm { mac_u64, .. } => {
                    Self::run_bt_rfcomm_loop(
                        mac_u64,
                        running,
                        state,
                        last_error,
                        target_fps,
                        compression,
                        fps_actual,
                        total_sent,
                        last_comp,
                        frx,
                        crx,
                        event_tx,
                    );
                }
                ConnectTarget::SerialCom {
                    port_name,
                    baud_rate,
                } => {
                    Self::run_serial_loop(
                        port_name,
                        baud_rate,
                        running,
                        state,
                        last_error,
                        target_fps,
                        compression,
                        fps_actual,
                        total_sent,
                        last_comp,
                        frx,
                        crx,
                        event_tx,
                    );
                }
            }
        });
    }

    pub fn send_frame(&self, buffer: [u8; PAYLOAD_SIZE]) {
        let s = self.state();
        if s != CommState::Connected && s != CommState::Simulating {
            return;
        }
        if let Some(tx) = self.frame_tx.lock().as_ref() {
            if tx.try_send(buffer).is_err() {
                self.dropped_frames.fetch_add(1, Ordering::Relaxed);
            }
        }
    }

    pub fn send_command_bytes(&self, bytes: Vec<u8>) {
        if self.state() != CommState::Connected {
            return;
        }
        if let Some(tx) = self.cmd_tx.lock().as_ref() {
            let _ = tx.send(bytes);
        }
    }

    pub fn send_contrast(&self, contrast: u8) {
        self.send_command_bytes(build_response("CONTRAST", Some(&contrast.to_string())));
    }

    #[allow(clippy::too_many_arguments)]
    fn run_bt_rfcomm_loop(
        mac_u64: u64,
        running: Arc<AtomicBool>,
        state: Arc<RwLock<CommState>>,
        last_error: Arc<RwLock<String>>,
        target_fps: Arc<AtomicU32>,
        compression: Arc<AtomicBool>,
        fps_actual: Arc<Mutex<f32>>,
        total_sent: Arc<AtomicU64>,
        last_comp: Arc<AtomicUsize>,
        frx: Receiver<[u8; PAYLOAD_SIZE]>,
        crx: Receiver<Vec<u8>>,
        event_tx: Sender<Esp32Event>,
    ) {
        unsafe {
            let mut wsa = WSADATA::default();
            if WSAStartup(0x0202, &mut wsa) != 0 {
                *last_error.write() = "WSAStartup failed".to_string();
                *state.write() = CommState::Disconnected;
                running.store(false, Ordering::SeqCst);
                return;
            }

            let sock: SOCKET = match socket(AF_BTH as i32, SOCK_STREAM, BTHPROTO_RFCOMM) {
                Ok(s) if s != INVALID_SOCKET => s,
                _ => {
                    *last_error.write() = "Failed to create Bluetooth RFCOMM socket".to_string();
                    *state.write() = CommState::Disconnected;
                    running.store(false, Ordering::SeqCst);
                    return;
                }
            };

            let rcv_timeout: i32 = 50;
            let snd_timeout: i32 = 1500;
            let _ = setsockopt(
                sock,
                SOL_SOCKET,
                SO_RCVTIMEO,
                Some(std::slice::from_raw_parts(
                    &rcv_timeout as *const i32 as *const u8,
                    4,
                )),
            );
            let _ = setsockopt(
                sock,
                SOL_SOCKET,
                SO_SNDTIMEO,
                Some(std::slice::from_raw_parts(
                    &snd_timeout as *const i32 as *const u8,
                    4,
                )),
            );

            let addr = SockAddrBth {
                address_family: AF_BTH,
                bt_addr: mac_u64,
                service_class_id: SPP_SERVICE_UUID,
                port: 0,
            };

            let res = connect(
                sock,
                &addr as *const SockAddrBth as *const SOCKADDR,
                std::mem::size_of::<SockAddrBth>() as i32,
            );
            if res == SOCKET_ERROR {
                *last_error.write() =
                    "Bluetooth RFCOMM connect failed (pastikan ESP32 menyala & tidak terhubung ke HP)"
                        .to_string();
                closesocket(sock);
                *state.write() = CommState::Disconnected;
                running.store(false, Ordering::SeqCst);
                return;
            }

            *state.write() = CommState::Connected;

            // Send initial PING
            let ping = build_response("PING", None);
            let _ = send(sock, &ping, Default::default());

            // Spawn RX thread
            let rx_running = running.clone();
            let rx_sock = sock.0;
            let rx_handle = thread::spawn(move || {
                let s = SOCKET(rx_sock);
                let mut buf = [0u8; 256];
                let mut line_buf = String::new();
                while rx_running.load(Ordering::Relaxed) {
                    let n = recv(s, &mut buf, Default::default());
                    if n > 0 {
                        let chunk = String::from_utf8_lossy(&buf[..n as usize]);
                        line_buf.push_str(&chunk);
                        while let Some(pos) = line_buf.find('\n') {
                            let line = line_buf[..pos].to_string();
                            line_buf.drain(..=pos);
                            if let Some(ev) = parse_esp32_message(&line) {
                                let _ = event_tx.send(ev);
                            }
                        }
                    } else if n == 0 {
                        // Connection closed by peer
                        rx_running.store(false, Ordering::SeqCst);
                        break;
                    }
                }
            });

            // TX loop
            let mut counter = 0u32;
            let mut timer = Instant::now();
            while running.load(Ordering::Relaxed) {
                while let Ok(cmd) = crx.try_recv() {
                    if send(sock, &cmd, Default::default()) == SOCKET_ERROR {
                        *last_error.write() = "Bluetooth write error".to_string();
                        running.store(false, Ordering::SeqCst);
                        break;
                    }
                }
                if !running.load(Ordering::Relaxed) {
                    break;
                }

                if let Ok(frame) = frx.recv_timeout(Duration::from_millis(50)) {
                    let (packet, comp_len) =
                        build_frame_packet(&frame, compression.load(Ordering::Relaxed));
                    last_comp.store(comp_len, Ordering::Relaxed);
                    if send(sock, &packet, Default::default()) == SOCKET_ERROR {
                        *last_error.write() = "Bluetooth stream disconnected".to_string();
                        running.store(false, Ordering::SeqCst);
                        break;
                    }
                    total_sent.fetch_add(1, Ordering::Relaxed);
                    counter += 1;

                    let elapsed = timer.elapsed().as_secs_f32();
                    if elapsed >= 1.0 {
                        *fps_actual.lock() = counter as f32 / elapsed;
                        counter = 0;
                        timer = Instant::now();
                    }

                    let fps = target_fps.load(Ordering::Relaxed).max(5);
                    thread::sleep(Duration::from_millis((1000 / fps) as u64));
                }
            }

            running.store(false, Ordering::SeqCst);
            closesocket(sock);
            let _ = rx_handle.join();
            *state.write() = CommState::Disconnected;
            *fps_actual.lock() = 0.0;
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn run_serial_loop(
        port_name: String,
        baud_rate: u32,
        running: Arc<AtomicBool>,
        state: Arc<RwLock<CommState>>,
        last_error: Arc<RwLock<String>>,
        target_fps: Arc<AtomicU32>,
        compression: Arc<AtomicBool>,
        fps_actual: Arc<Mutex<f32>>,
        total_sent: Arc<AtomicU64>,
        last_comp: Arc<AtomicUsize>,
        frx: Receiver<[u8; PAYLOAD_SIZE]>,
        crx: Receiver<Vec<u8>>,
        event_tx: Sender<Esp32Event>,
    ) {
        let port = match serialport::new(&port_name, baud_rate)
            .timeout(Duration::from_millis(50))
            .open()
        {
            Ok(p) => p,
            Err(e) => {
                *last_error.write() = format!("Failed to open {}: {}", port_name, e);
                *state.write() = CommState::Disconnected;
                running.store(false, Ordering::SeqCst);
                return;
            }
        };

        let mut tx_port: Box<dyn SerialPort> = port;
        let mut rx_port = match tx_port.try_clone() {
            Ok(p) => p,
            Err(e) => {
                *last_error.write() = format!("Serial clone error: {}", e);
                *state.write() = CommState::Disconnected;
                running.store(false, Ordering::SeqCst);
                return;
            }
        };

        *state.write() = CommState::Connected;
        let _ = tx_port.write_all(&build_response("PING", None));

        let rx_running = running.clone();
        let rx_handle = thread::spawn(move || {
            let mut buf = [0u8; 256];
            let mut line_buf = String::new();
            while rx_running.load(Ordering::Relaxed) {
                match rx_port.read(&mut buf) {
                    Ok(n) if n > 0 => {
                        let chunk = String::from_utf8_lossy(&buf[..n]);
                        line_buf.push_str(&chunk);
                        while let Some(pos) = line_buf.find('\n') {
                            let line = line_buf[..pos].to_string();
                            line_buf.drain(..=pos);
                            if let Some(ev) = parse_esp32_message(&line) {
                                let _ = event_tx.send(ev);
                            }
                        }
                    }
                    Ok(_) => {}
                    Err(ref e) if e.kind() == std::io::ErrorKind::TimedOut => {}
                    Err(_) => {
                        rx_running.store(false, Ordering::SeqCst);
                        break;
                    }
                }
            }
        });

        let mut counter = 0u32;
        let mut timer = Instant::now();
        while running.load(Ordering::Relaxed) {
            while let Ok(cmd) = crx.try_recv() {
                if tx_port.write_all(&cmd).is_err() {
                    *last_error.write() = "Serial write error".to_string();
                    running.store(false, Ordering::SeqCst);
                    break;
                }
            }
            if !running.load(Ordering::Relaxed) {
                break;
            }

            if let Ok(frame) = frx.recv_timeout(Duration::from_millis(50)) {
                let (packet, comp_len) =
                    build_frame_packet(&frame, compression.load(Ordering::Relaxed));
                last_comp.store(comp_len, Ordering::Relaxed);
                if tx_port.write_all(&packet).is_err() {
                    *last_error.write() = "Serial connection lost".to_string();
                    running.store(false, Ordering::SeqCst);
                    break;
                }
                total_sent.fetch_add(1, Ordering::Relaxed);
                counter += 1;

                let elapsed = timer.elapsed().as_secs_f32();
                if elapsed >= 1.0 {
                    *fps_actual.lock() = counter as f32 / elapsed;
                    counter = 0;
                    timer = Instant::now();
                }

                let fps = target_fps.load(Ordering::Relaxed).max(5);
                thread::sleep(Duration::from_millis((1000 / fps) as u64));
            }
        }

        running.store(false, Ordering::SeqCst);
        let _ = rx_handle.join();
        *state.write() = CommState::Disconnected;
        *fps_actual.lock() = 0.0;
    }
}
