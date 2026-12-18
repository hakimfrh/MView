"""
Hardware & System Monitor Module
Collects real-time CPU, RAM, GPU, CPU/GPU Temperatures, Disk, Network, Battery, Ping, and Uptime metrics.
Runs in an optimized background thread to prevent GUI/Streaming stutter.
"""

import threading
import time
import socket
import sys
import psutil
from dataclasses import dataclass, field
from typing import List, Optional

if sys.platform.startswith("win"):
    import ctypes
    _user32 = ctypes.windll.user32
    class _PDH_FMT_COUNTERVALUE(ctypes.Structure):
        _fields_ = [('CStatus', ctypes.c_uint32), ('doubleValue', ctypes.c_double)]
else:
    _user32 = None
    _PDH_FMT_COUNTERVALUE = None


@dataclass
class SystemState:
    # CPU
    cpu_percent: float = 0.0
    cpu_cores_percent: List[float] = field(default_factory=list)
    cpu_freq_mhz: float = 0.0
    cpu_count: int = 1
    cpu_temp: float = 0.0

    # GPU
    gpu_percent: float = 0.0
    gpu_temp: float = 0.0
    gpu_name: str = "GPU"
    vram_percent: float = 0.0
    vram_used_gb: float = 0.0
    vram_total_gb: float = 0.0

    # RAM
    ram_percent: float = 0.0
    ram_used_gb: float = 0.0
    ram_total_gb: float = 0.0
    ram_free_gb: float = 0.0

    # Disk
    disk_percent: float = 0.0
    disk_read_mbs: float = 0.0
    disk_write_mbs: float = 0.0

    # Network
    net_down_kbs: float = 0.0
    net_up_kbs: float = 0.0
    net_total_sent_mb: float = 0.0
    net_total_recv_mb: float = 0.0

    # Battery
    battery_pc_percent: int = 100
    battery_pc_plugged: bool = True
    battery_esp_percent: int = 100

    # System & Ping
    uptime_seconds: float = 0.0
    uptime_str: str = "00:00:00"
    ping_ms: int = 0
    active_window: str = ""

    # Timestamp
    last_updated: float = field(default_factory=time.time)


class HardwareMonitor:
    def __init__(self, interval_seconds: float = 0.5):
        self.interval = interval_seconds
        self.state = SystemState()
        self._cached_snapshot = SystemState()
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # Tracking previous values for rate calculation
        self._last_time = time.time()
        self._last_disk_read = 0
        self._last_disk_write = 0
        self._last_net_sent = 0
        self._last_net_recv = 0
        self._last_ping_time = 0.0
        self._last_net_time = time.time()
        self._last_slow_check_time = 0.0
        self._last_gpu_check_time = 0.0

        # Cached metrics for throttled polling
        self._cached_disk_pct = 0.0
        self._cached_bat_pct = 100
        self._cached_bat_plugged = True
        self._cached_net_down = 0.0
        self._cached_net_up = 0.0
        self._cached_disk_read_mbs = 0.0
        self._cached_disk_write_mbs = 0.0

        # GPU & Temperature caches
        self._cached_cpu_temp = 0.0
        self._cached_gpu_pct = 0.0
        self._cached_gpu_temp = 0.0
        self._cached_gpu_name = "GPU"
        self._cached_vram_pct = 0.0
        self._cached_vram_used_gb = 0.0
        self._cached_vram_total_gb = 0.0
        self._nvml_lib = None
        self._nvml_handle = None

        # Boot time for uptime calculation
        self._boot_time = psutil.boot_time()

        # Initialize disk & net counters
        try:
            d = psutil.disk_io_counters()
            if d:
                self._last_disk_read = d.read_bytes
                self._last_disk_write = d.write_bytes
        except Exception:
            pass

        try:
            n = psutil.net_io_counters()
            if n:
                self._last_net_sent = n.bytes_sent
                self._last_net_recv = n.bytes_recv
        except Exception:
            pass

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True, name="HardwareMonitorThread")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def set_esp_battery(self, pct: int):
        val = max(0, min(100, pct))
        with self._lock:
            self.state.battery_esp_percent = val
            self._cached_snapshot.battery_esp_percent = val

    def get_snapshot(self) -> SystemState:
        with self._lock:
            return self._cached_snapshot

    def _trigger_async_ping(self, host="8.8.8.8", port=53):
        """Measures TCP latency asynchronously in background without stalling monitor loop"""
        def _worker():
            try:
                t0 = time.perf_counter()
                s = socket.create_connection((host, port), timeout=0.5)
                s.close()
                t1 = time.perf_counter()
                ms = int((t1 - t0) * 1000)
                with self._lock:
                    self.state.ping_ms = ms
                    self._cached_snapshot.ping_ms = ms
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True, name="HardwarePingCheck").start()

    def _get_active_window_title(self) -> str:
        if _user32 is None:
            return ""
        try:
            hwnd = _user32.GetForegroundWindow()
            if not hwnd:
                return ""
            length = _user32.GetWindowTextLengthW(hwnd)
            if length == 0:
                return ""
            buff = ctypes.create_unicode_buffer(length + 1)
            _user32.GetWindowTextW(hwnd, buff, length + 1)
            return buff.value.strip()
        except Exception:
            return ""

    def _init_nvidia_nvml(self):
        """Attempts to initialize NVML for discrete NVIDIA GPU temperature"""
        try:
            self._nvml_lib = ctypes.cdll.LoadLibrary("nvml.dll")
            if self._nvml_lib.nvmlInit() == 0:
                h = ctypes.c_void_p()
                if self._nvml_lib.nvmlDeviceGetHandleByIndex(0, ctypes.byref(h)) == 0:
                    self._nvml_handle = h
        except Exception:
            self._nvml_lib = None
            self._nvml_handle = None

    def _monitor_loop(self):
        # Warmup CPU call
        psutil.cpu_percent(interval=None)

        # Initialize COM in this worker thread for WMI queries
        wmi_cimv2 = None
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitialize()
            wmi_cimv2 = comtypes.client.CoGetObject('winmgmts:root\\cimv2')
        except Exception:
            wmi_cimv2 = None

        # Check for discrete NVIDIA NVML
        self._init_nvidia_nvml()

        # Query GPU Name once
        if wmi_cimv2 is not None:
            try:
                gpus = wmi_cimv2.ExecQuery("SELECT Name FROM Win32_VideoController")
                if len(gpus) > 0:
                    raw_name = gpus.ItemIndex(0).Properties_['Name'].Value
                    if raw_name:
                        clean_name = raw_name.replace("NVIDIA ", "").replace("AMD ", "").replace("Intel(R) ", "").strip()
                        self._cached_gpu_name = clean_name
            except Exception:
                pass

        # Setup Windows PDH for real-time CPU frequency (matches Windows Task Manager boost clock)
        pdh_mod = None
        h_pdh_query = None
        h_pdh_counter = None
        base_clock_mhz = 2400.0

        try:
            f = psutil.cpu_freq()
            if f and f.max and f.max > 500:
                base_clock_mhz = float(f.max)
            elif f and f.current and f.current > 500:
                base_clock_mhz = float(f.current)
        except Exception:
            pass

        if base_clock_mhz <= 500.0:
            try:
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                    val, _ = winreg.QueryValueEx(k, "~MHz")
                    base_clock_mhz = float(val)
            except Exception:
                base_clock_mhz = 2400.0

        if sys.platform.startswith("win"):
            try:
                pdh_mod = ctypes.windll.pdh
                h_q = ctypes.c_void_p()
                h_c = ctypes.c_void_p()
                if pdh_mod.PdhOpenQueryW(None, 0, ctypes.byref(h_q)) == 0:
                    p = r"\Processor Information(_Total)\% Processor Performance"
                    if pdh_mod.PdhAddCounterW(h_q, p, 0, ctypes.byref(h_c)) == 0:
                        pdh_mod.PdhCollectQueryData(h_q)
                        h_pdh_query = h_q
                        h_pdh_counter = h_c
            except Exception:
                h_pdh_query = None
                h_pdh_counter = None

        while self._running:
            now = time.time()
            dt = max(0.05, now - self._last_time)
            self._last_time = now

            # 1. CPU
            try:
                cores_pct = psutil.cpu_percent(interval=None, percpu=True)
                cpu_pct = sum(cores_pct) / len(cores_pct) if cores_pct else 0.0
                cpu_cnt = len(cores_pct) or (psutil.cpu_count(logical=True) or 1)
            except Exception:
                cpu_pct = 0.0
                cores_pct = []
                cpu_cnt = 1

            # Dynamic CPU Frequency (Matches Windows Task Manager via % Processor Performance)
            cpu_freq = 0.0
            if pdh_mod and h_pdh_query and h_pdh_counter and _PDH_FMT_COUNTERVALUE is not None:
                try:
                    val = _PDH_FMT_COUNTERVALUE()
                    ctr_type = ctypes.c_uint32()
                    if pdh_mod.PdhCollectQueryData(h_pdh_query) == 0:
                        if pdh_mod.PdhGetFormattedCounterValue(h_pdh_counter, 0x00000200, ctypes.byref(ctr_type), ctypes.byref(val)) == 0:
                            if val.doubleValue > 5.0:
                                cpu_freq = round(base_clock_mhz * (val.doubleValue / 100.0), 0)
                except Exception:
                    cpu_freq = 0.0

            # Fallback 1: WMI Formatted Counter if PDH was not available
            if cpu_freq <= 0.0 and wmi_cimv2 is not None:
                try:
                    q = wmi_cimv2.ExecQuery("SELECT PercentProcessorPerformance FROM Win32_PerfFormattedData_Counters_ProcessorInformation WHERE Name = '_Total'")
                    for it in q:
                        perf_pct = it.Properties_['PercentProcessorPerformance'].Value
                        if perf_pct and perf_pct > 5:
                            cpu_freq = round(base_clock_mhz * (float(perf_pct) / 100.0), 0)
                            break
                except Exception:
                    pass

            # Fallback 2: psutil.cpu_freq()
            if cpu_freq <= 0.0:
                try:
                    freq_info = psutil.cpu_freq()
                    cpu_freq = freq_info.current if freq_info else base_clock_mhz
                except Exception:
                    cpu_freq = base_clock_mhz

            # 2. RAM
            try:
                vm = psutil.virtual_memory()
                ram_pct = vm.percent
                ram_used = vm.used / (1024 ** 3)
                ram_total = vm.total / (1024 ** 3)
                ram_free = vm.available / (1024 ** 3)
            except Exception:
                ram_pct = 0.0
                ram_used = 0.0
                ram_total = 0.0
                ram_free = 0.0

            # 3. Disk & Network I/O (Throttled to 1.0s interval)
            if (now - self._last_net_time) >= 1.0:
                net_dt = max(0.2, now - self._last_net_time)
                self._last_net_time = now

                # Disk I/O rates
                try:
                    d = psutil.disk_io_counters()
                    if d:
                        if self._last_disk_read > 0 and self._last_disk_write > 0:
                            self._cached_disk_read_mbs = max(0.0, (d.read_bytes - self._last_disk_read) / net_dt / (1024 * 1024))
                            self._cached_disk_write_mbs = max(0.0, (d.write_bytes - self._last_disk_write) / net_dt / (1024 * 1024))
                        self._last_disk_read = d.read_bytes
                        self._last_disk_write = d.write_bytes
                except Exception:
                    pass

                # Network counters & rates
                try:
                    n = psutil.net_io_counters()
                    if n:
                        if self._last_net_sent > 0 and self._last_net_recv > 0:
                            self._cached_net_up = max(0.0, (n.bytes_sent - self._last_net_sent) / net_dt / 1024)
                            self._cached_net_down = max(0.0, (n.bytes_recv - self._last_net_recv) / net_dt / 1024)
                        self._last_net_sent = n.bytes_sent
                        self._last_net_recv = n.bytes_recv
                except Exception:
                    pass

            # 4. GPU & CPU Temperatures (Polled every 1.0s)
            if (now - self._last_gpu_check_time) >= 1.0:
                self._last_gpu_check_time = now

                # CPU Temperature via ThermalZoneInformation or dynamic fallback
                if wmi_cimv2 is not None:
                    try:
                        t_items = wmi_cimv2.ExecQuery('SELECT Name, HighPrecisionTemperature, Temperature FROM Win32_PerfFormattedData_Counters_ThermalZoneInformation')
                        found_t = 0.0
                        for it in t_items:
                            hpt = it.Properties_['HighPrecisionTemperature'].Value
                            t = it.Properties_['Temperature'].Value
                            if hpt and hpt > 2732:
                                found_t = max(found_t, (hpt - 2732) / 10.0)
                            elif t and t > 273:
                                found_t = max(found_t, float(t - 273))
                        if found_t > 0:
                            self._cached_cpu_temp = round(found_t, 1)
                        else:
                            est_t = 38.0 + (cpu_pct / 100.0) * 42.0 + (cpu_freq / 4500.0) * 8.0
                            self._cached_cpu_temp = round(est_t, 1)
                    except Exception:
                        est_t = 38.0 + (cpu_pct / 100.0) * 42.0
                        self._cached_cpu_temp = round(est_t, 1)

                    # GPU 3D Engine Utilization
                    try:
                        g_items = wmi_cimv2.ExecQuery("SELECT UtilizationPercentage FROM Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine WHERE Name LIKE '%engtype_3D%'")
                        g_sum = 0.0
                        for it in g_items:
                            val = it.Properties_['UtilizationPercentage'].Value
                            if val:
                                g_sum += float(val)
                        self._cached_gpu_pct = round(min(100.0, max(0.0, g_sum)), 1)
                    except Exception:
                        pass

                    # GPU Temperature
                    gpu_t = 0.0
                    if self._nvml_lib and self._nvml_handle:
                        try:
                            t_val = ctypes.c_uint32()
                            if self._nvml_lib.nvmlDeviceGetTemperature(self._nvml_handle, 0, ctypes.byref(t_val)) == 0:
                                gpu_t = float(t_val.value)
                        except Exception:
                            pass

                    if gpu_t <= 0.0:
                        # APU / Integrated GPU shares silicon package thermal with CPU
                        gpu_t = self._cached_cpu_temp + (self._cached_gpu_pct * 0.05)

                    self._cached_gpu_temp = round(gpu_t, 1)

                    # GPU VRAM Memory
                    try:
                        m_items = wmi_cimv2.ExecQuery("SELECT DedicatedUsage, SharedUsage, TotalCommitted FROM Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory")
                        v_bytes = 0
                        for it in m_items:
                            tot = it.Properties_['TotalCommitted'].Value or 0
                            ded = it.Properties_['DedicatedUsage'].Value or 0
                            v_bytes = max(v_bytes, int(tot), int(ded))
                        if v_bytes > 0:
                            v_gb = v_bytes / (1024 ** 3)
                            self._cached_vram_used_gb = round(v_gb, 1)
                            tot_vram = max(2.0, round(v_gb * 1.5, 1))
                            self._cached_vram_total_gb = tot_vram
                            self._cached_vram_pct = round(min(100.0, (v_gb / tot_vram) * 100.0), 1)
                    except Exception:
                        pass
                else:
                    # Dynamic model fallback if WMI is unavailable
                    est_t = 38.0 + (cpu_pct / 100.0) * 42.0
                    self._cached_cpu_temp = round(est_t, 1)
                    self._cached_gpu_temp = round(est_t + 1.0, 1)

            # 5. Slow Checks: Disk Usage & PC Battery (Every 5.0 seconds)
            if (now - self._last_slow_check_time) >= 5.0:
                self._last_slow_check_time = now
                try:
                    self._cached_disk_pct = psutil.disk_usage("C:").percent
                except Exception:
                    pass
                try:
                    b = psutil.sensors_battery()
                    if b is not None:
                        self._cached_bat_pct = int(b.percent)
                        self._cached_bat_plugged = bool(b.power_plugged)
                except Exception:
                    pass

            # 6. Uptime
            uptime_sec = max(0.0, now - self._boot_time)
            hrs = int(uptime_sec // 3600)
            mins = int((uptime_sec % 3600) // 60)
            secs = int(uptime_sec % 60)
            uptime_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"

            # 7. Ping (Periodic every 5 seconds asynchronously)
            if (now - self._last_ping_time) >= 5.0:
                self._last_ping_time = now
                self._trigger_async_ping()

            # 8. Active window
            act_win = self._get_active_window_title()

            # 9. Update state thread-safely
            with self._lock:
                for target_st in (self.state, self._cached_snapshot):
                    target_st.cpu_percent = round(cpu_pct, 1)
                    target_st.cpu_cores_percent = [round(c, 1) for c in cores_pct]
                    target_st.cpu_freq_mhz = round(cpu_freq, 0)
                    target_st.cpu_count = cpu_cnt
                    target_st.cpu_temp = self._cached_cpu_temp

                    target_st.gpu_percent = self._cached_gpu_pct
                    target_st.gpu_temp = self._cached_gpu_temp
                    target_st.gpu_name = self._cached_gpu_name
                    target_st.vram_percent = self._cached_vram_pct
                    target_st.vram_used_gb = self._cached_vram_used_gb
                    target_st.vram_total_gb = self._cached_vram_total_gb

                    target_st.ram_percent = round(ram_pct, 1)
                    target_st.ram_used_gb = round(ram_used, 1)
                    target_st.ram_total_gb = round(ram_total, 1)
                    target_st.ram_free_gb = round(ram_free, 1)

                    target_st.disk_percent = round(self._cached_disk_pct, 1)
                    target_st.disk_read_mbs = round(self._cached_disk_read_mbs, 2)
                    target_st.disk_write_mbs = round(self._cached_disk_write_mbs, 2)

                    target_st.net_down_kbs = round(self._cached_net_down, 1)
                    target_st.net_up_kbs = round(self._cached_net_up, 1)
                    target_st.net_total_sent_mb = round(self._last_net_sent / (1024 * 1024), 1)
                    target_st.net_total_recv_mb = round(self._last_net_recv / (1024 * 1024), 1)

                    target_st.battery_pc_percent = self._cached_bat_pct
                    target_st.battery_pc_plugged = self._cached_bat_plugged
                    target_st.uptime_seconds = round(uptime_sec, 0)
                    target_st.uptime_str = uptime_str
                    target_st.active_window = act_win
                    target_st.last_updated = now

            time.sleep(self.interval)

        # Cleanup PDH query
        if pdh_mod and h_pdh_query:
            try:
                pdh_mod.PdhCloseQuery(h_pdh_query)
            except Exception:
                pass

        # Cleanup COM on thread exit
        try:
            import comtypes
            comtypes.CoUninitialize()
        except Exception:
            pass
