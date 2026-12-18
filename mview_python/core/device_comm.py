"""
Device Communication Module
Handles high-speed serial & Bluetooth communication with ESP32 OLED HUD,
intelligent Bluetooth COM port discovery & mapping, and button event dispatch.
"""

import threading
import time
import socket
import queue
import re
import subprocess
import json
import sys
from enum import Enum
from typing import Optional, Callable, List, Dict, Any
import serial
import serial.tools.list_ports

if sys.platform.startswith("win"):
    import winreg
else:
    winreg = None

from core.protocol import build_frame_packet, parse_esp32_message, build_response


class CommState(Enum):
    DISCONNECTED = "Disconnected"
    CONNECTING = "Connecting"
    CONNECTED = "Connected"
    SIMULATING = "Simulating (Virtual)"


class DeviceComm:
    def __init__(self, target_fps: int = 30):
        self.target_fps = target_fps
        self.compression_enabled: bool = True
        self.last_compressed_size: int = 1024
        self.state = CommState.DISCONNECTED
        self.port_name: str = ""
        self.baud_rate: int = 115200
        self.is_bluetooth_rfcomm: bool = False
        self.bt_mac_address: str = ""
        self.last_error: str = ""

        # Sockets & Serial
        self._serial: Optional[serial.Serial] = None
        self._bt_socket: Optional[socket.socket] = None

        # Threading & queues
        self._running = False
        self._tx_queue: queue.Queue = queue.Queue(maxsize=1) # 1-frame buffer for zero latency
        self._tx_thread: Optional[threading.Thread] = None
        self._rx_thread: Optional[threading.Thread] = None
        self._state_lock = threading.Lock()

        # Callbacks
        self.on_command_received: Optional[Callable[[str, Optional[str]], None]] = None
        self.on_state_changed: Optional[Callable[[CommState], None]] = None
        self.on_battery_received: Optional[Callable[[int], None]] = None

        # Metrics
        self.fps_actual: float = 0.0
        self.total_frames_sent: int = 0
        self.dropped_frames: int = 0
        self._fps_counter: int = 0
        self._fps_timer: float = time.time()

    _bt_cache: Dict[str, str] = {}
    _bt_cache_time: float = 0.0

    @classmethod
    def _get_bluetooth_name_map(cls) -> Dict[str, str]:
        """Queries Windows Registry (sub-millisecond) or cached PnP to map MACs to Friendly Names"""
        now = time.time()
        if cls._bt_cache and (now - cls._bt_cache_time) < 60.0:
            return cls._bt_cache

        mac_to_name = {}

        # 1. Fast Windows Registry lookup (instant, zero process overhead)
        if winreg is not None:
            try:
                reg_path = r"SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices"
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, reg_path) as dev_key:
                    num_subkeys = winreg.QueryInfoKey(dev_key)[0]
                    for i in range(num_subkeys):
                        mac = winreg.EnumKey(dev_key, i).upper()
                        try:
                            with winreg.OpenKey(dev_key, mac) as item:
                                raw_val, _ = winreg.QueryValueEx(item, "Name")
                                if isinstance(raw_val, bytes):
                                    fname = raw_val.split(b"\x00")[0].decode("utf-8", errors="ignore").strip()
                                else:
                                    fname = str(raw_val).strip()
                                if fname:
                                    mac_to_name[mac] = fname
                        except Exception:
                            pass
            except Exception:
                pass

        # 2. Fallback to PowerShell only if registry returned nothing
        if not mac_to_name:
            try:
                ps_cmd = 'Get-PnpDevice -Class Bluetooth | Select-Object FriendlyName, InstanceId | ConvertTo-Json'
                raw = subprocess.check_output(['powershell', '-Command', ps_cmd], timeout=2.0).decode('utf-8', errors='ignore')
                devs = json.loads(raw)
                if isinstance(devs, dict):
                    devs = [devs]
                for d in devs:
                    fname = d.get('FriendlyName', '')
                    inst_id = d.get('InstanceId', '')
                    m = re.search(r'([0-9A-Fa-f]{12})', inst_id)
                    if m:
                        mac = m.group(1).upper()
                        if fname and not fname.endswith('Avrcp Transport') and not fname.endswith('Service'):
                            mac_to_name[mac] = fname
            except Exception:
                pass

        cls._bt_cache = mac_to_name
        cls._bt_cache_time = now
        return mac_to_name

    @classmethod
    def list_serial_ports(cls) -> List[Dict[str, Any]]:
        """
        Returns all COM ports, automatically matching Bluetooth ports to their
        friendly device names (e.g. MView_HUD) and prioritizing the ESP32.
        """
        bt_names = cls._get_bluetooth_name_map()
        ports = []

        try:
            for p in serial.tools.list_ports.comports():
                hwid = p.hwid or ""
                desc = p.description or ""
                device_name = desc

                # Check if this COM port has a Bluetooth MAC address in its HWID
                # Format: BTHENUM\{...}_...&2&<MAC12>_...
                mac_match = re.search(r'&([0-9A-Fa-f]{12})_', hwid)
                is_mview = False
                is_usb_esp = any(k in (desc + hwid).lower() for k in ["ch340", "cp210", "uart", "usb-serial", "esp32"])

                if mac_match:
                    mac = mac_match.group(1).upper()
                    bt_name = bt_names.get(mac, "")
                    if "mview" in bt_name.lower():
                        device_name = f"[ESP32] {p.device} - {bt_name} (Bluetooth SPP)"
                        is_mview = True
                    elif bt_name:
                        device_name = f"{p.device} - {bt_name} (Bluetooth)"
                    else:
                        device_name = f"{p.device} - Bluetooth Serial ({mac})"
                elif is_usb_esp:
                    device_name = f"[USB] {p.device} - {desc} (ESP32 USB)"
                    is_mview = True
                else:
                    device_name = f"{p.device} - {desc}"

                ports.append({
                    "port": p.device,
                    "description": device_name,
                    "is_mview": is_mview,
                    "hwid": hwid
                })

            # Sort: MView ports first
            ports.sort(key=lambda x: (not x["is_mview"], x["port"]))
        except Exception:
            pass
        return ports

    @classmethod
    def find_mview_port(cls) -> Optional[str]:
        """Attempts to auto-detect the COM port for MView_HUD"""
        ports = cls.list_serial_ports()
        for p in ports:
            if p["is_mview"]:
                return p["port"]
        return None

    def set_fps(self, fps: int):
        self.target_fps = max(1, min(30, fps))

    def start_simulation(self):
        """Starts virtual simulation mode without hardware"""
        self.disconnect()
        with self._state_lock:
            self.state = CommState.SIMULATING
            self._running = True
        self._start_threads()
        if self.on_state_changed:
            self.on_state_changed(self.state)

    def connect_serial(self, port: str, baud: int = 115200) -> bool:
        """Connects via Serial COM Port (USB or Bluetooth Virtual COM)"""
        self.disconnect()
        self.port_name = port
        self.baud_rate = baud
        self.is_bluetooth_rfcomm = False
        self.last_error = ""

        self._set_state(CommState.CONNECTING)

        try:
            # Open serial port with 2.0s timeout
            self._serial = serial.Serial(
                port=port,
                baudrate=baud,
                timeout=0.1,
                write_timeout=1.0
            )
            # Send initial ping
            self._serial.write(b"PING\n")
            self._set_state(CommState.CONNECTED)
            self._running = True
            self._start_threads()
            return True
        except Exception as e:
            self.last_error = str(e)
            self.disconnect()
            return False

    def connect_rfcomm(self, mac_address: str, channel: int = 1) -> bool:
        """Connects via Windows native Bluetooth RFCOMM socket"""
        self.disconnect()
        self.bt_mac_address = mac_address
        self.is_bluetooth_rfcomm = True
        self.last_error = ""

        self._set_state(CommState.CONNECTING)

        try:
            s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
            s.settimeout(4.0)
            s.connect((mac_address, channel))
            s.settimeout(0.1)
            self._bt_socket = s
            self._bt_socket.send(b"PING\n")
            self._set_state(CommState.CONNECTED)
            self._running = True
            self._start_threads()
            return True
        except Exception as e:
            self.last_error = str(e)
            self.disconnect()
            return False

    def disconnect(self):
        self._running = False
        with self._state_lock:
            if self._serial:
                try:
                    self._serial.close()
                except Exception:
                    pass
                self._serial = None

            if self._bt_socket:
                try:
                    self._bt_socket.close()
                except Exception:
                    pass
                self._bt_socket = None

            self.state = CommState.DISCONNECTED

        # Clear TX queue
        while not self._tx_queue.empty():
            try:
                self._tx_queue.get_nowait()
            except Exception:
                break

        if self.on_state_changed:
            self.on_state_changed(self.state)

    def send_frame(self, page_buffer_1024: bytes):
        """Enqueue frame for transmission. If queue is full, drop oldest frame to prevent latency"""
        if self.state not in (CommState.CONNECTED, CommState.SIMULATING):
            return

        try:
            if self._tx_queue.full():
                try:
                    self._tx_queue.get_nowait()
                    self.dropped_frames += 1
                except Exception:
                    pass
            self._tx_queue.put_nowait(page_buffer_1024)
        except Exception:
            pass

    def send_raw_text(self, text: str):
        """Send response line (e.g. RES:OK:NEXT) back to ESP32"""
        if not text.endswith("\n"):
            text += "\n"
        data = text.encode("ascii")
        try:
            if self._serial and self._serial.is_open:
                self._serial.write(data)
            elif self._bt_socket:
                self._bt_socket.sendall(data)
        except Exception:
            pass

    def send_response(self, command_type: str, arg: Optional[str] = None):
        """Send formatted response to ESP32"""
        packet = build_response(command_type, arg)
        try:
            if self._serial and self._serial.is_open:
                self._serial.write(packet)
            elif self._bt_socket:
                self._bt_socket.sendall(packet)
        except Exception:
            pass

    def _set_state(self, new_state: CommState):
        with self._state_lock:
            self.state = new_state
        if self.on_state_changed:
            self.on_state_changed(new_state)

    def _start_threads(self):
        self._tx_thread = threading.Thread(target=self._tx_loop, daemon=True, name="DeviceCommTX")
        self._tx_thread.start()

        if self.state == CommState.CONNECTED:
            self._rx_thread = threading.Thread(target=self._rx_loop, daemon=True, name="DeviceCommRX")
            self._rx_thread.start()

    def _tx_loop(self):
        """Zero-latency frame transmission loop aligned with dynamic UI render pacing"""
        consecutive_errors = 0
        while self._running:
            try:
                page_buf = self._tx_queue.get(timeout=0.1)
                packet = build_frame_packet(page_buf, compress=self.compression_enabled)
                self.last_compressed_size = len(packet)

                if self.state == CommState.CONNECTED:
                    if self._serial and self._serial.is_open:
                        self._serial.write(packet)
                        # Intentionally NO self._serial.flush() here:
                        # Windows RFCOMM virtual serial handles buffer drainage asynchronously.
                        # Calling flush() causes driver stalls and serial timeout exceptions.
                    elif self._bt_socket:
                        self._bt_socket.sendall(packet)

                self.total_frames_sent += 1
                self._fps_counter += 1
                consecutive_errors = 0  # Frame succeeded: reset counter

                now = time.time()
                if (now - self._fps_timer) >= 1.0:
                    self.fps_actual = self._fps_counter / (now - self._fps_timer)
                    self._fps_counter = 0
                    self._fps_timer = now

            except queue.Empty:
                pass
            except Exception as e:
                consecutive_errors += 1
                time.sleep(0.04)
                # Tolerate up to 6 consecutive frame failures before triggering disconnect
                if consecutive_errors >= 6:
                    self.last_error = f"TX connection interrupted: {e}"
                    if self.state == CommState.CONNECTED:
                        self.disconnect()
                    break

    def _rx_loop(self):
        """Reads incoming text commands from ESP32 with error tolerance"""
        rx_buf = ""
        consecutive_rx_errors = 0
        while self._running and self.state == CommState.CONNECTED:
            try:
                raw_chunk = b""
                if self._serial and self._serial.is_open:
                    if self._serial.in_waiting > 0:
                        raw_chunk = self._serial.read(self._serial.in_waiting)
                    else:
                        time.sleep(0.01)
                elif self._bt_socket:
                    try:
                        raw_chunk = self._bt_socket.recv(256)
                    except socket.timeout:
                        raw_chunk = b""

                if raw_chunk:
                    consecutive_rx_errors = 0
                    text_chunk = raw_chunk.decode("ascii", errors="ignore")
                    rx_buf += text_chunk

                    while "\n" in rx_buf:
                        line, rx_buf = rx_buf.split("\n", 1)
                        line = line.strip()
                        if not line:
                            continue

                        event_type, val = parse_esp32_message(line)

                        if event_type == "BATTERY" and val is not None:
                            try:
                                pct = int(val)
                                if self.on_battery_received:
                                    self.on_battery_received(pct)
                                self.send_response("BATTERY", val)
                            except ValueError:
                                pass

                        elif event_type == "PING":
                            self.send_response("PING")

                        elif event_type:
                            if self.on_command_received:
                                self.on_command_received(event_type, val)

            except Exception as e:
                consecutive_rx_errors += 1
                time.sleep(0.05)
                if consecutive_rx_errors >= 6:
                    self.last_error = f"RX connection interrupted: {e}"
                    if self.state == CommState.CONNECTED:
                        self.disconnect()
                    break
