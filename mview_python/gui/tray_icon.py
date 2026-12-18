"""
System Tray Companion for MView Studio
Runs MView silently in the Windows system tray when closed/minimized.
Provides right-click context menu for quick scene switching, connection control, and exit.
"""

import os
import threading
from typing import Callable, Optional
from PIL import Image
import pystray
from pystray import MenuItem as item, Menu

from core.settings_manager import get_resource_path
from core.device_comm import DeviceComm, CommState
from engine.template_manager import TemplateManager


class MViewTrayIcon:
    def __init__(
        self,
        template_mgr: TemplateManager,
        device_comm: DeviceComm,
        on_open: Callable[[], None],
        on_next_scene: Callable[[], None],
        on_prev_scene: Callable[[], None],
        on_select_scene: Callable[[int], None],
        on_toggle_connect: Callable[[], None],
        on_exit: Callable[[], None],
    ):
        self.template_mgr = template_mgr
        self.device_comm = device_comm
        self.on_open = on_open
        self.on_next_scene = on_next_scene
        self.on_prev_scene = on_prev_scene
        self.on_select_scene = on_select_scene
        self.on_toggle_connect = on_toggle_connect
        self.on_exit = on_exit

        self._icon: Optional[pystray.Icon] = None
        self._notified_minimize = False
        self._image = self._load_icon_image()

    def _load_icon_image(self) -> Image.Image:
        """Loads assets/icon.ico or generates a clean fallback icon"""
        try:
            ico_path = get_resource_path("assets/icon.ico")
            if os.path.exists(ico_path):
                img = Image.open(ico_path)
                return img.resize((64, 64))
        except Exception:
            pass
        # Fallback 64x64 icon
        img = Image.new("RGBA", (64, 64), color=(18, 22, 31, 255))
        return img

    def build_menu(self) -> Menu:
        """Constructs the right-click tray context menu dynamically"""
        # 1. Primary Open action (default double-click target)
        items = [
            item("Open MView Studio", lambda icon, itm: self.on_open(), default=True),
            Menu.SEPARATOR,
        ]

        # 2. Scene Switcher Submenu
        cur_idx = self.template_mgr.current_index
        scene_items = []
        for i, tpl in enumerate(self.template_mgr.templates):
            def make_action(idx: int):
                return lambda icon, itm: self.on_select_scene(idx)

            def make_checked(idx: int):
                return lambda itm: self.template_mgr.current_index == idx

            scene_items.append(
                item(
                    f"{i + 1}. {tpl.name}",
                    make_action(i),
                    checked=make_checked(i),
                    radio=True
                )
            )

        items.append(item("Switch Scene / Layout", Menu(*scene_items)))
        items.append(item("Next Scene", lambda icon, itm: self.on_next_scene()))
        items.append(item("Previous Scene", lambda icon, itm: self.on_prev_scene()))
        items.append(Menu.SEPARATOR)

        # 3. Quick Connection Toggle
        is_conn = (self.device_comm.state == CommState.CONNECTED)
        conn_label = "Disconnect ESP32" if is_conn else "Connect ESP32"
        items.append(item(conn_label, lambda icon, itm: self.on_toggle_connect()))
        items.append(Menu.SEPARATOR)

        # 4. Exit Application
        items.append(item("Exit MView Studio", lambda icon, itm: self.on_exit()))

        return Menu(*items)

    def start(self):
        """Starts the system tray icon in a non-blocking background thread"""
        if self._icon is not None:
            return

        self._icon = pystray.Icon(
            "mview_studio",
            self._image,
            "MView Studio - Hardware OLED Companion",
            self.build_menu()
        )
        self._icon.run_detached()

    def update_menu(self):
        """Refreshes menu items and checked states"""
        if self._icon:
            try:
                self._icon.menu = self.build_menu()
            except Exception:
                pass

    def notify(self, title: str, message: str):
        """Displays Windows balloon/toast notification from tray"""
        if self._icon:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def notify_minimized_once(self):
        """Shows notification the first time window is closed to tray"""
        if not self._notified_minimize:
            self._notified_minimize = True
            self.notify(
                "MView Studio",
                "Aplikasi tetap berjalan di background untuk streaming OLED.\nKlik kanan ikon tray untuk ganti scene atau keluar."
            )

    def stop(self):
        """Stops the system tray icon cleanly"""
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
