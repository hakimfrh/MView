"""
Media Controller Module
Integrates with Windows System Media Transport Controls (WinSDK SMTC)
and Win32 Media Keys to retrieve track metadata and control playback.
"""

import threading
import time
import asyncio
import ctypes
from dataclasses import dataclass
from typing import Optional

try:
    from pycaw.pycaw import AudioUtilities
    PYCAW_AVAILABLE = True
except Exception:
    PYCAW_AVAILABLE = False

try:
    from winsdk.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as SMTCManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus
    )
    WINSDK_AVAILABLE = True
except Exception:
    WINSDK_AVAILABLE = False

# Win32 Virtual Key codes
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
VK_MEDIA_NEXT_TRACK = 0xB0
VK_MEDIA_PREV_TRACK = 0xB1
VK_MEDIA_STOP = 0xB2
VK_MEDIA_PLAY_PAUSE = 0xB3


def _send_virtual_key(vk_code: int):
    """Simulates pressing and releasing a multimedia keyboard key"""
    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(vk_code, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(vk_code, 0, 2, 0) # KEYEVENTF_KEYUP = 2
    except Exception:
        pass


@dataclass
class MediaState:
    title: str = "No Track Playing"
    artist: str = ""
    album: str = ""
    is_playing: bool = False
    source_app: str = ""
    position_sec: float = 0.0
    duration_sec: float = 0.0
    progress_percent: float = 0.0
    volume_percent: int = 50
    is_muted: bool = False
    last_updated: float = 0.0


class MediaController:
    def __init__(self, poll_interval: float = 0.5):
        self.poll_interval = poll_interval
        self.state = MediaState()
        self._cached_snapshot = MediaState()
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # WinSDK Session Manager
        self._smtc_manager = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # PyCAW endpoint volume
        self._endpoint_volume = None
        self._init_volume()

    def _init_volume(self):
        if not PYCAW_AVAILABLE:
            return
        try:
            spk = AudioUtilities.GetSpeakers()
            if hasattr(spk, 'EndpointVolume'):
                self._endpoint_volume = spk.EndpointVolume
        except Exception:
            self._endpoint_volume = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run_async_loop, daemon=True, name="MediaControllerThread")
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.0)

    def get_snapshot(self) -> MediaState:
        with self._lock:
            return self._cached_snapshot

    # ==========================================
    # Playback Controls (Non-blocking background dispatch)
    # ==========================================
    def play_pause(self):
        """Toggle play/pause asynchronously without blocking Tkinter GUI thread"""
        def _exec():
            handled = False
            if WINSDK_AVAILABLE and self._smtc_manager and self._loop and self._loop.is_running():
                try:
                    fut = asyncio.run_coroutine_threadsafe(self._async_play_pause(), self._loop)
                    fut.result(timeout=0.3)
                    handled = True
                except Exception:
                    handled = False
            if not handled:
                _send_virtual_key(VK_MEDIA_PLAY_PAUSE)
        threading.Thread(target=_exec, daemon=True, name="MediaPlayPause").start()

    async def _async_play_pause(self):
        if WINSDK_AVAILABLE and self._smtc_manager:
            try:
                session = self._smtc_manager.get_current_session()
                if session:
                    await session.try_toggle_play_pause_async()
                    return
            except Exception:
                pass
        _send_virtual_key(VK_MEDIA_PLAY_PAUSE)

    def next_track(self):
        """Skip to next track asynchronously without blocking Tkinter GUI thread"""
        def _exec():
            handled = False
            if WINSDK_AVAILABLE and self._smtc_manager and self._loop and self._loop.is_running():
                try:
                    fut = asyncio.run_coroutine_threadsafe(self._async_next(), self._loop)
                    fut.result(timeout=0.3)
                    handled = True
                except Exception:
                    handled = False
            if not handled:
                _send_virtual_key(VK_MEDIA_NEXT_TRACK)
        threading.Thread(target=_exec, daemon=True, name="MediaNext").start()

    async def _async_next(self):
        if WINSDK_AVAILABLE and self._smtc_manager:
            try:
                session = self._smtc_manager.get_current_session()
                if session:
                    await session.try_skip_next_async()
                    return
            except Exception:
                pass
        _send_virtual_key(VK_MEDIA_NEXT_TRACK)

    def prev_track(self):
        """Go to previous track asynchronously without blocking Tkinter GUI thread"""
        def _exec():
            handled = False
            if WINSDK_AVAILABLE and self._smtc_manager and self._loop and self._loop.is_running():
                try:
                    fut = asyncio.run_coroutine_threadsafe(self._async_prev(), self._loop)
                    fut.result(timeout=0.3)
                    handled = True
                except Exception:
                    handled = False
            if not handled:
                _send_virtual_key(VK_MEDIA_PREV_TRACK)
        threading.Thread(target=_exec, daemon=True, name="MediaPrev").start()

    async def _async_prev(self):
        if WINSDK_AVAILABLE and self._smtc_manager:
            try:
                session = self._smtc_manager.get_current_session()
                if session:
                    await session.try_skip_previous_async()
                    return
            except Exception:
                pass
        _send_virtual_key(VK_MEDIA_PREV_TRACK)

    def volume_up(self, step: float = 0.05):
        """Increase master volume"""
        if self._endpoint_volume:
            try:
                cur = self._endpoint_volume.GetMasterVolumeLevelScalar()
                self._endpoint_volume.SetMasterVolumeLevelScalar(min(1.0, cur + step), None)
                return
            except Exception:
                pass
        _send_virtual_key(VK_VOLUME_UP)

    def volume_down(self, step: float = 0.05):
        """Decrease master volume"""
        if self._endpoint_volume:
            try:
                cur = self._endpoint_volume.GetMasterVolumeLevelScalar()
                self._endpoint_volume.SetMasterVolumeLevelScalar(max(0.0, cur - step), None)
                return
            except Exception:
                pass
        _send_virtual_key(VK_VOLUME_DOWN)

    def toggle_mute(self):
        """Toggle audio mute"""
        if self._endpoint_volume:
            try:
                cur = self._endpoint_volume.GetMute()
                self._endpoint_volume.SetMute(not cur, None)
                return
            except Exception:
                pass
        _send_virtual_key(VK_VOLUME_MUTE)

    # ==========================================
    # Polling Loop
    # ==========================================
    def _run_async_loop(self):
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(self._polling_coroutine())
        finally:
            self._loop.close()
            self._loop = None

    async def _polling_coroutine(self):
        if WINSDK_AVAILABLE:
            try:
                self._smtc_manager = await SMTCManager.request_async()
            except Exception:
                self._smtc_manager = None

        while self._running:
            title = "No Track Playing"
            artist = ""
            album = ""
            is_playing = False
            source_app = ""
            pos_sec = 0.0
            dur_sec = 0.0
            pct = 0.0

            if WINSDK_AVAILABLE and self._smtc_manager:
                try:
                    session = self._smtc_manager.get_current_session()
                    if session:
                        source_app = session.source_app_user_model_id or ""
                        # Media metadata
                        props = await session.try_get_media_properties_async()
                        if props:
                            title = props.title or title
                            artist = props.artist or ""
                            album = props.album_title or ""

                        # Playback info
                        playback = session.get_playback_info()
                        if playback:
                            is_playing = (playback.playback_status == PlaybackStatus.PLAYING)

                        # Timeline
                        timeline = session.get_timeline_properties()
                        if timeline:
                            if timeline.position:
                                pos_sec = timeline.position.total_seconds()
                            if timeline.end_time:
                                dur_sec = timeline.end_time.total_seconds()
                            if dur_sec > 0:
                                pct = min(100.0, (pos_sec / dur_sec) * 100.0)
                except Exception:
                    pass

            # Volume info via PyCAW
            vol_pct = 50
            is_muted = False
            if self._endpoint_volume:
                try:
                    vol_scalar = self._endpoint_volume.GetMasterVolumeLevelScalar()
                    vol_pct = int(vol_scalar * 100)
                    is_muted = bool(self._endpoint_volume.GetMute())
                except Exception:
                    pass

            with self._lock:
                for target_st in (self.state, self._cached_snapshot):
                    target_st.title = title
                    target_st.artist = artist
                    target_st.album = album
                    target_st.is_playing = is_playing
                    target_st.source_app = source_app
                    target_st.position_sec = round(pos_sec, 1)
                    target_st.duration_sec = round(dur_sec, 1)
                    target_st.progress_percent = round(pct, 1)
                    target_st.volume_percent = vol_pct
                    target_st.is_muted = is_muted
                    target_st.last_updated = time.time()

            await asyncio.sleep(self.poll_interval)
