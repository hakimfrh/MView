"""
Floating Mini-OLED Window (Desktop HUD)
Frameless, draggable, always-on-top desktop companion widget.
Allows running MView as a stylish floating HUD on Windows without hardware.
"""

import tkinter as tk
from typing import Optional, Callable
from PIL import ImageTk, Image

from engine.canvas import Canvas128x64


class FloatingOledWindow:
    def __init__(
        self,
        canvas_engine: Canvas128x64,
        scale: int = 3,
        theme: str = "Cyan",
        on_next_template: Optional[Callable[[], None]] = None,
        on_prev_template: Optional[Callable[[], None]] = None,
        on_close_callback: Optional[Callable[[], None]] = None
    ):
        self.canvas_engine = canvas_engine
        self.scale = scale
        self.theme = theme
        self.on_next_template = on_next_template
        self.on_prev_template = on_prev_template
        self.on_close_callback = on_close_callback

        self.root: Optional[tk.Toplevel] = None
        self.label: Optional[tk.Label] = None
        self._photo_ref = None

        # Drag tracking
        self._drag_start_x = 0
        self._drag_start_y = 0

    def show(self, parent):
        if self.root and self.root.winfo_exists():
            self.root.lift()
            return

        self.root = tk.Toplevel(parent)
        self.root.title("MView Mini-OLED HUD")
        self.root.overrideredirect(True)       # Frameless
        self.root.attributes("-topmost", True)  # Always on top
        self.root.configure(bg="#05080c")

        # Size: 128*scale x 64*scale + border
        w = 128 * self.scale + 4
        h = 64 * self.scale + 4
        # Position near bottom right by default
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = sw - w - 40
        y = sh - h - 80
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        # Border frame
        border = tk.Frame(self.root, bg="#1a2530", padx=2, pady=2)
        border.pack(fill="both", expand=True)

        self.label = tk.Label(border, bg="#000000", bd=0)
        self.label.pack(fill="both", expand=True)

        # Dragging events
        self.label.bind("<ButtonPress-1>", self._on_start_drag)
        self.label.bind("<B1-Motion>", self._on_drag)

        # Double click to cycle next template
        self.label.bind("<Double-Button-1>", lambda e: self.on_next_template() if self.on_next_template else None)

        # Right-click context menu
        self._build_context_menu()
        self.label.bind("<Button-3>", self._show_context_menu)

        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def is_open(self) -> bool:
        return self.root is not None and self.root.winfo_exists()

    def update_frame(self):
        """Refreshes the display with latest canvas frame"""
        if not self.is_open():
            return

        try:
            preview_img = self.canvas_engine.to_rgb_preview(scale=self.scale, theme_name=self.theme, grid=True)
            self._photo_ref = ImageTk.PhotoImage(preview_img)
            self.label.configure(image=self._photo_ref)
        except Exception:
            pass

    def close(self):
        if self.root and self.root.winfo_exists():
            self.root.destroy()
        self.root = None
        if self.on_close_callback:
            self.on_close_callback()

    def _on_start_drag(self, event):
        self._drag_start_x = event.x
        self._drag_start_y = event.y

    def _on_drag(self, event):
        dx = event.x - self._drag_start_x
        dy = event.y - self._drag_start_y
        new_x = self.root.winfo_x() + dx
        new_y = self.root.winfo_y() + dy
        self.root.geometry(f"+{new_x}+{new_y}")

    def _build_context_menu(self):
        self.menu = tk.Menu(self.root, tearoff=0, bg="#161b22", fg="#c9d1d9", activebackground="#1f6feb")
        # Template control
        self.menu.add_command(label="Next Template (Cycle)", command=lambda: self.on_next_template() if self.on_next_template else None)
        self.menu.add_command(label="Prev Template (Cycle)", command=lambda: self.on_prev_template() if self.on_prev_template else None)
        self.menu.add_separator()

        # Theme submenu
        theme_menu = tk.Menu(self.menu, tearoff=0, bg="#161b22", fg="#c9d1d9")
        for t in ["Cyan", "Amber", "White", "Green"]:
            theme_menu.add_command(label=t, command=lambda chosen=t: self._set_theme(chosen))
        self.menu.add_cascade(label="OLED Phosphor Glow", menu=theme_menu)

        # Scale submenu
        scale_menu = tk.Menu(self.menu, tearoff=0, bg="#161b22", fg="#c9d1d9")
        for sc in [2, 3, 4, 5]:
            scale_menu.add_command(label=f"{sc}x ({128*sc}x{64*sc})", command=lambda s=sc: self._set_scale(s))
        self.menu.add_cascade(label="Scale Size", menu=scale_menu)

        # Opacity submenu
        alpha_menu = tk.Menu(self.menu, tearoff=0, bg="#161b22", fg="#c9d1d9")
        for alpha in [1.0, 0.9, 0.8, 0.6]:
            alpha_menu.add_command(label=f"{int(alpha*100)}%", command=lambda a=alpha: self.root.attributes("-alpha", a))
        self.menu.add_cascade(label="Window Opacity", menu=alpha_menu)

        self.menu.add_separator()
        self.menu.add_command(label="Close Floating OLED", command=self.close)

    def _set_theme(self, theme_name: str):
        self.theme = theme_name
        self.update_frame()

    def _set_scale(self, scale_val: int):
        self.scale = scale_val
        w = 128 * self.scale + 4
        h = 64 * self.scale + 4
        self.root.geometry(f"{w}x{h}")
        self.update_frame()

    def _show_context_menu(self, event):
        self.menu.post(event.x_root, event.y_root)
