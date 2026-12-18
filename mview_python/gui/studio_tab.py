"""
Template Studio & Widget Customizer Tab
Full visual editor allowing users to create, customize, and arrange
any widget on the 128x64 OLED canvas in real time.
"""

import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from typing import Callable, Optional, Dict, Any, List

from engine.template_manager import TemplateManager, Template
from engine.widget_base import WidgetBase
from engine.widgets import (
    TextWidget, VUMeterWidget, SpectrumWidget, ProgressBarWidget,
    GraphWidget, BatteryWidget, IconWidget, ShapeWidget, ScreenMirrorWidget,
    create_widget_from_dict
)
from gui.theme import Theme


class StudioTab(ctk.CTkFrame):
    def __init__(
        self,
        master,
        template_mgr: TemplateManager,
        on_template_selected: Callable[[int], None],
        on_layout_modified: Callable[[], None],
        **kwargs
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.template_mgr = template_mgr
        self.on_template_selected = on_template_selected
        self.on_layout_modified = on_layout_modified

        self.selected_widget: Optional[WidgetBase] = None
        self._inspector_controls: Dict[str, Any] = {}

        self._build_ui()
        self.refresh_templates_list()

    def _build_ui(self):
        # 2-column layout: Left = Template List, Right = Widget List & Inspector
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)

        # ==========================================
        # LEFT COLUMN: Template Manager
        # ==========================================
        left_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=0)
        left_col.grid_rowconfigure(1, weight=1)
        left_col.grid_columnconfigure(0, weight=1)

        # Header
        t_header = ctk.CTkFrame(left_col, fg_color="transparent")
        t_header.grid(row=0, column=0, sticky="ew", padx=12, pady=(12, 6))

        lbl_t_title = ctk.CTkLabel(
            t_header, text="Layouts / Scenes",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        lbl_t_title.pack(side="left")

        # Scrollable template list
        self.tpl_scroll = ctk.CTkScrollableFrame(left_col, fg_color="transparent")
        self.tpl_scroll.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)

        # Action Buttons
        btn_bar = ctk.CTkFrame(left_col, fg_color="transparent")
        btn_bar.grid(row=2, column=0, sticky="ew", padx=8, pady=(4, 12))

        btn_new_tpl = ctk.CTkButton(
            btn_bar, text="+ New", width=60, height=26,
            fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER, text_color=Theme.ACCENT_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_add_template
        )
        btn_new_tpl.pack(side="left", padx=2)

        btn_dup_tpl = ctk.CTkButton(
            btn_bar, text="Duplicate", width=70, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11),
            command=self._on_duplicate_template
        )
        btn_dup_tpl.pack(side="left", padx=2)

        btn_del_tpl = ctk.CTkButton(
            btn_bar, text="Delete", width=60, height=26,
            fg_color=Theme.DANGER, hover_color=Theme.DANGER_BG, text_color="#ffffff",
            corner_radius=6, font=ctk.CTkFont(size=11),
            command=self._on_delete_template
        )
        btn_del_tpl.pack(side="left", padx=2)

        btn_exp_tpl = ctk.CTkButton(
            btn_bar, text="Export", width=60, height=26,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11),
            command=self._on_export_templates
        )
        btn_exp_tpl.pack(side="right", padx=2)

        # ==========================================
        # RIGHT COLUMN: Widget List & Property Inspector
        # ==========================================
        right_col = ctk.CTkFrame(
            self,
            fg_color=Theme.CARD_BG,
            corner_radius=10,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=0)
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_columnconfigure(1, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        # Header & Add Widget Toolbar
        w_header = ctk.CTkFrame(right_col, fg_color="transparent")
        w_header.grid(row=0, column=0, columnspan=2, sticky="ew", padx=12, pady=(12, 6))

        self.lbl_selected_tpl = ctk.CTkLabel(
            w_header, text="Widgets",
            font=ctk.CTkFont(size=13, weight="bold"), text_color=Theme.TEXT_PRIMARY
        )
        self.lbl_selected_tpl.pack(side="left")

        # Add Widget Combo & Button
        self.combo_widget_type = ctk.CTkComboBox(
            w_header,
            values=["Text", "VU Meter", "Spectrum", "Progress Bar", "Graph", "Battery", "Icon", "Shape", "Screen Mirror"],
            width=120, height=26, state="readonly",
            fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
            dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY
        )
        self.combo_widget_type.set("Text")
        self.combo_widget_type.pack(side="right", padx=(4, 0))

        btn_add_w = ctk.CTkButton(
            w_header, text="+ Add Widget", width=90, height=26,
            fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER, text_color=Theme.ACCENT_TEXT,
            corner_radius=6, font=ctk.CTkFont(size=11, weight="bold"),
            command=self._on_add_widget
        )
        btn_add_w.pack(side="right", padx=4)

        # Sub-Column 1: Widgets in Current Template
        widget_subcol = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        widget_subcol.grid(row=1, column=0, sticky="nsew", padx=(10, 5), pady=(0, 10))
        widget_subcol.grid_rowconfigure(0, weight=1)
        widget_subcol.grid_columnconfigure(0, weight=1)

        self.widget_scroll = ctk.CTkScrollableFrame(widget_subcol, fg_color="transparent")
        self.widget_scroll.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)

        # Widget management buttons (Move Up, Move Down, Delete)
        w_tools = ctk.CTkFrame(widget_subcol, fg_color="transparent")
        w_tools.grid(row=1, column=0, sticky="ew", padx=4, pady=4)

        btn_w_up = ctk.CTkButton(
            w_tools, text="Up", width=45, height=24,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10),
            command=self._on_widget_up
        )
        btn_w_up.pack(side="left", padx=2)

        btn_w_down = ctk.CTkButton(
            w_tools, text="Down", width=45, height=24,
            fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
            corner_radius=4, font=ctk.CTkFont(size=10),
            command=self._on_widget_down
        )
        btn_w_down.pack(side="left", padx=2)

        btn_w_del = ctk.CTkButton(
            w_tools, text="Remove", width=60, height=24,
            fg_color=Theme.DANGER, hover_color=Theme.DANGER_BG, text_color="#ffffff",
            corner_radius=4, font=ctk.CTkFont(size=10),
            command=self._on_delete_widget
        )
        btn_w_del.pack(side="right", padx=2)

        # Sub-Column 2: Dynamic Property Inspector
        inspector_subcol = ctk.CTkFrame(
            right_col,
            fg_color=Theme.CARD_SUB_BG,
            corner_radius=8,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        inspector_subcol.grid(row=1, column=1, sticky="nsew", padx=(5, 10), pady=(0, 10))
        inspector_subcol.grid_rowconfigure(1, weight=1)
        inspector_subcol.grid_columnconfigure(0, weight=1)

        insp_header = ctk.CTkLabel(
            inspector_subcol, text="Property Inspector",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=Theme.TEXT_SECONDARY
        )
        insp_header.grid(row=0, column=0, sticky="w", padx=10, pady=(8, 4))

        self.inspector_scroll = ctk.CTkScrollableFrame(inspector_subcol, fg_color="transparent")
        self.inspector_scroll.grid(row=1, column=0, sticky="nsew", padx=6, pady=4)

    # ==========================================
    # Template List Rendering
    # ==========================================
    def refresh_templates_list(self):
        for widget in self.tpl_scroll.winfo_children():
            widget.destroy()

        cur_idx = self.template_mgr.current_index
        for idx, tpl in enumerate(self.template_mgr.templates):
            is_active = (idx == cur_idx)
            item_bg = Theme.CARD_SUB_BG if is_active else "transparent"

            row_frame = ctk.CTkFrame(self.tpl_scroll, fg_color=item_bg, corner_radius=6)
            row_frame.pack(fill="x", padx=2, pady=2)

            # Cycle Checkbox
            var_cycle = tk.BooleanVar(value=tpl.cycle_active)
            chk_cycle = ctk.CTkCheckBox(
                row_frame, text="", variable=var_cycle, width=18, checkbox_width=16, checkbox_height=16,
                fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER,
                command=lambda t=tpl, v=var_cycle: self._on_cycle_toggled(t, v)
            )
            chk_cycle.pack(side="left", padx=(6, 2), pady=6)

            # Template Name Button (selects template)
            btn_select = ctk.CTkButton(
                row_frame, text=tpl.name, anchor="w", fg_color="transparent",
                hover_color=Theme.BTN_HOVER,
                text_color=Theme.ACCENT if is_active else Theme.TEXT_PRIMARY,
                font=ctk.CTkFont(size=12, weight="bold" if is_active else "normal"),
                command=lambda i=idx: self._select_template(i)
            )
            btn_select.pack(side="left", fill="x", expand=True, padx=2)

        cur_tpl = self.template_mgr.get_current_template()
        if cur_tpl:
            self.lbl_selected_tpl.configure(text=f"Widgets: {cur_tpl.name}")
        self.refresh_widgets_list()

    def _select_template(self, index: int):
        self.template_mgr.set_current_index(index)
        self.selected_widget = None
        self.refresh_templates_list()
        self.on_template_selected(index)

    def _on_cycle_toggled(self, tpl: Template, var: tk.BooleanVar):
        tpl.cycle_active = var.get()
        self.template_mgr.save_to_file()

    def _on_add_template(self):
        name = f"Layout {len(self.template_mgr.templates) + 1}"
        new_tpl = self.template_mgr.add_template(name)
        self.template_mgr.set_current_index(len(self.template_mgr.templates) - 1)
        self.refresh_templates_list()
        self.on_layout_modified()

    def _on_duplicate_template(self):
        cur_idx = self.template_mgr.current_index
        dup = self.template_mgr.duplicate_template(cur_idx)
        if dup:
            self.template_mgr.set_current_index(cur_idx + 1)
            self.refresh_templates_list()
            self.on_layout_modified()

    def _on_delete_template(self):
        cur_idx = self.template_mgr.current_index
        if len(self.template_mgr.templates) <= 1:
            messagebox.showwarning("Warning", "Cannot delete the last remaining template.")
            return
        if messagebox.askyesno("Confirm Delete", f"Delete template '{self.template_mgr.templates[cur_idx].name}'?"):
            self.template_mgr.delete_template(cur_idx)
            self.refresh_templates_list()
            self.on_layout_modified()

    def _on_export_templates(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON Files", "*.json")])
        if file_path:
            import json
            try:
                data = [t.to_dict() for t in self.template_mgr.templates]
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
                messagebox.showinfo("Export Successful", f"Exported {len(data)} templates.")
            except Exception as e:
                messagebox.showerror("Export Failed", str(e))

    # ==========================================
    # Widget List Rendering
    # ==========================================
    def refresh_widgets_list(self):
        for widget in self.widget_scroll.winfo_children():
            widget.destroy()

        cur_tpl = self.template_mgr.get_current_template()
        if not cur_tpl:
            return

        for w in cur_tpl.widgets:
            is_selected = (w == self.selected_widget)
            item_bg = Theme.ACCENT if is_selected else Theme.CARD_BG

            w_frame = ctk.CTkFrame(self.widget_scroll, fg_color=item_bg, corner_radius=6)
            w_frame.pack(fill="x", padx=2, pady=2)

            # Visible toggle
            var_vis = tk.BooleanVar(value=w.visible)
            chk_vis = ctk.CTkCheckBox(
                w_frame, text="", variable=var_vis, width=16, checkbox_width=14, checkbox_height=14,
                fg_color=Theme.ACCENT, hover_color=Theme.ACCENT_HOVER,
                command=lambda target_w=w, v=var_vis: self._on_widget_vis_toggled(target_w, v)
            )
            chk_vis.pack(side="left", padx=(4, 2), pady=4)

            # Type badge
            badge_text = w.widget_type[:4].upper()
            lbl_type = ctk.CTkLabel(
                w_frame, text=badge_text, font=ctk.CTkFont(size=9, weight="bold"),
                text_color=Theme.ACCENT_TEXT if is_selected else Theme.TEXT_MUTED
            )
            lbl_type.pack(side="left", padx=2)

            # Name button
            btn_w = ctk.CTkButton(
                w_frame, text=w.name, anchor="w", fg_color="transparent",
                hover_color=Theme.BTN_HOVER if not is_selected else Theme.ACCENT,
                text_color=Theme.ACCENT_TEXT if is_selected else Theme.TEXT_PRIMARY,
                font=ctk.CTkFont(size=11),
                command=lambda target_w=w: self._select_widget(target_w)
            )
            btn_w.pack(side="left", fill="x", expand=True, padx=2)

        self.refresh_inspector()

    def _select_widget(self, widget: WidgetBase):
        self.selected_widget = widget
        self.refresh_widgets_list()

    def _on_widget_vis_toggled(self, widget: WidgetBase, var: tk.BooleanVar):
        widget.visible = var.get()
        self.template_mgr.save_to_file()
        self.on_layout_modified()

    def _on_add_widget(self):
        cur_tpl = self.template_mgr.get_current_template()
        if not cur_tpl:
            return

        w_type = self.combo_widget_type.get()
        new_w = None
        count = len(cur_tpl.widgets) + 1

        if w_type == "Text":
            new_w = TextWidget(name=f"Text_{count}", x=10, y=10, w=60, h=12, template="{cpu}% CPU")
        elif w_type == "VU Meter":
            new_w = VUMeterWidget(name=f"VUMeter_{count}", x=5, y=10, w=58, h=30, source="output", style="analog_needle")
        elif w_type == "Spectrum":
            new_w = SpectrumWidget(name=f"Spectrum_{count}", x=2, y=20, w=124, h=25, source="output", num_bars=16)
        elif w_type == "Progress Bar":
            new_w = ProgressBarWidget(name=f"Bar_{count}", x=10, y=10, w=60, h=8, metric="cpu")
        elif w_type == "Graph":
            new_w = GraphWidget(name=f"Graph_{count}", x=2, y=20, w=124, h=25, metric="cpu")
        elif w_type == "Battery":
            new_w = BatteryWidget(name=f"Battery_{count}", x=10, y=10, target="pc")
        elif w_type == "Icon":
            new_w = IconWidget(name=f"Icon_{count}", x=5, y=5, icon_name="cpu_8")
        elif w_type == "Shape":
            new_w = ShapeWidget(name=f"Line_{count}", x=0, y=10, w=128, h=1, shape_type="line_h")
        elif w_type == "Screen Mirror":
            new_w = ScreenMirrorWidget(name=f"Mirror_{count}", x=0, y=0, w=128, h=64, source_mode="entire_screen", contrast_mode="auto", dither=True)

        if new_w:
            new_w.z_index = len(cur_tpl.widgets)
            cur_tpl.widgets.append(new_w)
            self.selected_widget = new_w
            self.template_mgr.save_to_file()
            self.refresh_widgets_list()
            self.on_layout_modified()

    def _on_delete_widget(self):
        cur_tpl = self.template_mgr.get_current_template()
        if not cur_tpl or not self.selected_widget:
            return
        if self.selected_widget in cur_tpl.widgets:
            cur_tpl.widgets.remove(self.selected_widget)
            self.selected_widget = None
            self.template_mgr.save_to_file()
            self.refresh_widgets_list()
            self.on_layout_modified()

    def _on_widget_up(self):
        cur_tpl = self.template_mgr.get_current_template()
        if not cur_tpl or not self.selected_widget:
            return
        idx = cur_tpl.widgets.index(self.selected_widget)
        if idx > 0:
            cur_tpl.widgets[idx], cur_tpl.widgets[idx - 1] = cur_tpl.widgets[idx - 1], cur_tpl.widgets[idx]
            for i, w in enumerate(cur_tpl.widgets):
                w.z_index = i
            self.template_mgr.save_to_file()
            self.refresh_widgets_list()
            self.on_layout_modified()

    def _on_widget_down(self):
        cur_tpl = self.template_mgr.get_current_template()
        if not cur_tpl or not self.selected_widget:
            return
        idx = cur_tpl.widgets.index(self.selected_widget)
        if idx < len(cur_tpl.widgets) - 1:
            cur_tpl.widgets[idx], cur_tpl.widgets[idx + 1] = cur_tpl.widgets[idx + 1], cur_tpl.widgets[idx]
            for i, w in enumerate(cur_tpl.widgets):
                w.z_index = i
            self.template_mgr.save_to_file()
            self.refresh_widgets_list()
            self.on_layout_modified()

    # ==========================================
    # Dynamic Property Inspector
    # ==========================================
    def refresh_inspector(self):
        for widget in self.inspector_scroll.winfo_children():
            widget.destroy()

        self._inspector_controls.clear()

        if not self.selected_widget:
            lbl_empty = ctk.CTkLabel(self.inspector_scroll, text="Select a widget to inspect properties.", text_color=Theme.TEXT_MUTED)
            lbl_empty.pack(padx=10, pady=20)
            return

        schema = self.selected_widget.get_property_schema()

        for prop in schema:
            p_name = prop["name"]
            p_label = prop["label"]
            p_type = prop["type"]
            current_val = getattr(self.selected_widget, p_name, None)

            p_row = ctk.CTkFrame(self.inspector_scroll, fg_color="transparent")
            p_row.pack(fill="x", padx=4, pady=3)

            lbl = ctk.CTkLabel(p_row, text=p_label, width=90, anchor="w", font=ctk.CTkFont(size=11), text_color=Theme.TEXT_SECONDARY)
            lbl.pack(side="left")

            if p_type == "str":
                entry = ctk.CTkEntry(
                    p_row, height=24, font=ctk.CTkFont(size=11),
                    fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY
                )
                entry.insert(0, str(current_val or ""))
                entry.pack(side="right", fill="x", expand=True)
                entry.bind("<KeyRelease>", lambda e, pn=p_name, ent=entry: self._on_property_changed(pn, ent.get()))

            elif p_type == "int":
                min_v = prop.get("min", 0)
                max_v = prop.get("max", 128)
                val_slider = ctk.CTkSlider(
                    p_row, from_=min_v, to=max_v, number_of_steps=max_v - min_v,
                    height=16, button_color=Theme.ACCENT, progress_color=Theme.ACCENT,
                    command=lambda v, pn=p_name: self._on_slider_property_changed(pn, int(v))
                )
                val_slider.set(int(current_val or 0))
                val_slider.pack(side="left", fill="x", expand=True, padx=4)

                val_num_lbl = ctk.CTkLabel(p_row, text=str(current_val), width=28, font=ctk.CTkFont(size=11), text_color=Theme.TEXT_PRIMARY)
                val_num_lbl.pack(side="right")
                self._inspector_controls[f"{p_name}_lbl"] = val_num_lbl
                self._inspector_controls[f"{p_name}_slider"] = val_slider

            elif p_type == "bool":
                var_b = tk.BooleanVar(value=bool(current_val))
                sw = ctk.CTkSwitch(
                    p_row, text="", variable=var_b, width=38,
                    progress_color=Theme.ACCENT, button_color=Theme.ACCENT,
                    command=lambda pn=p_name, vb=var_b: self._on_property_changed(pn, vb.get())
                )
                sw.pack(side="right")

            elif p_type == "select":
                options = [str(o) for o in prop.get("options", [])]
                combo = ctk.CTkComboBox(
                    p_row, values=options, height=24, state="readonly",
                    fg_color=Theme.INPUT_BG, border_color=Theme.INPUT_BORDER, text_color=Theme.TEXT_PRIMARY,
                    dropdown_fg_color=Theme.CARD_BG, dropdown_text_color=Theme.TEXT_PRIMARY,
                    command=lambda chosen, pn=p_name: self._on_select_property_changed(pn, chosen)
                )
                combo.set(str(current_val))
                combo.pack(side="right", fill="x", expand=True)

        # Helper pills for TextWidget
        if isinstance(self.selected_widget, TextWidget):
            self._render_text_helper_pills()
        elif isinstance(self.selected_widget, SpectrumWidget):
            self._render_spectrum_helper_pills()
        elif isinstance(self.selected_widget, ScreenMirrorWidget):
            self._render_screen_mirror_helpers()

    def _render_spectrum_helper_pills(self):
        pills_frame = ctk.CTkFrame(
            self.inspector_scroll,
            fg_color=Theme.CARD_BG,
            corner_radius=6,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        pills_frame.pack(fill="x", padx=4, pady=8)

        lbl = ctk.CTkLabel(
            pills_frame, text="Quick Band Presets:",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
        )
        lbl.pack(anchor="w", padx=6, pady=(4, 2))

        pills_grid = ctk.CTkFrame(pills_frame, fg_color="transparent")
        pills_grid.pack(fill="x", padx=4, pady=4)

        presets = [8, 12, 16, 18, 24, 32, 48, 64]
        for i, val in enumerate(presets):
            btn = ctk.CTkButton(
                pills_grid, text=f"{val} B", width=40, height=20, font=ctk.CTkFont(size=9, weight="bold"),
                fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                corner_radius=4,
                command=lambda v=val: self._set_spectrum_num_bars(v)
            )
            btn.grid(row=i // 4, column=i % 4, padx=2, pady=2, sticky="ew")

    def _set_spectrum_num_bars(self, val: int):
        if self.selected_widget and hasattr(self.selected_widget, "num_bars"):
            self.selected_widget.num_bars = int(val)
            slider = self._inspector_controls.get("num_bars_slider")
            if slider:
                slider.set(val)
            lbl = self._inspector_controls.get("num_bars_lbl")
            if lbl:
                lbl.configure(text=str(val))
            self.template_mgr.save_to_file()
            self.on_layout_modified()

    def _render_text_helper_pills(self):
        pills_frame = ctk.CTkFrame(
            self.inspector_scroll,
            fg_color=Theme.CARD_BG,
            corner_radius=6,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        pills_frame.pack(fill="x", padx=4, pady=8)

        lbl = ctk.CTkLabel(
            pills_frame, text="Quick Insert Variable:",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
        )
        lbl.pack(anchor="w", padx=6, pady=(4, 2))

        vars_list = [
            ("{cpu}", "CPU%"), ("{cpu_temp}", "CPU°C"), ("{gpu}", "GPU%"),
            ("{gpu_temp}", "GPU°C"), ("{ram}", "RAM%"), ("{vram}", "VRAM%"),
            ("{media_title}", "Song"), ("{media_artist}", "Artist"),
            ("{time}", "Time"), ("{ping}", "Ping"), ("{net_down}", "Down"),
            ("{vol}", "Vol%"), ("{mic_peak}", "Mic%"), ("{out_peak}", "Out%")
        ]

        pills_grid = ctk.CTkFrame(pills_frame, fg_color="transparent")
        pills_grid.pack(fill="x", padx=4, pady=4)

        for i, (var_code, var_label) in enumerate(vars_list):
            btn = ctk.CTkButton(
                pills_grid, text=var_label, width=40, height=20, font=ctk.CTkFont(size=9),
                fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                corner_radius=4,
                command=lambda vc=var_code: self._insert_variable_into_template(vc)
            )
            btn.grid(row=i // 3, column=i % 3, padx=2, pady=2, sticky="ew")
            pills_grid.grid_columnconfigure(i % 3, weight=1)

    def _insert_variable_into_template(self, var_code: str):
        if isinstance(self.selected_widget, TextWidget):
            self.selected_widget.template += f" {var_code}"
            self.template_mgr.save_to_file()
            self.refresh_inspector()
            self.on_layout_modified()

    def _on_slider_property_changed(self, prop_name: str, val: int):
        if self.selected_widget:
            setattr(self.selected_widget, prop_name, val)
            lbl = self._inspector_controls.get(f"{prop_name}_lbl")
            if lbl:
                lbl.configure(text=str(val))
            self.template_mgr.save_to_file()
            self.on_layout_modified()

    def _on_select_property_changed(self, prop_name: str, choice: str):
        if self.selected_widget:
            try:
                choice = int(choice)
            except ValueError:
                pass
            setattr(self.selected_widget, prop_name, choice)
            self.template_mgr.save_to_file()
            self.on_layout_modified()
            if prop_name in ("source_mode", "contrast_mode"):
                self.refresh_inspector()

    def _render_screen_mirror_helpers(self):
        w = self.selected_widget
        if not isinstance(w, ScreenMirrorWidget):
            return

        from core.screen_mirror_engine import get_screen_mirror_engine
        engine = get_screen_mirror_engine()

        pills_frame = ctk.CTkFrame(
            self.inspector_scroll,
            fg_color=Theme.CARD_BG,
            corner_radius=6,
            border_width=1,
            border_color=Theme.CARD_BORDER
        )
        pills_frame.pack(fill="x", padx=4, pady=8)

        # Section A: Entire Screen Monitor Picker
        if w.source_mode == "entire_screen":
            lbl = ctk.CTkLabel(
                pills_frame, text="Display Monitor Picker:",
                font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
            )
            lbl.pack(anchor="w", padx=6, pady=(4, 2))

            monitors = engine.list_monitors()
            mon_options = [m["label"] for m in monitors] + ["All Displays (Combined Desktop)"]

            row_mon = ctk.CTkFrame(pills_frame, fg_color="transparent")
            row_mon.pack(fill="x", padx=4, pady=3)

            combo_mon = ctk.CTkComboBox(
                row_mon,
                values=mon_options,
                height=24,
                font=ctk.CTkFont(size=10),
                fg_color=Theme.INPUT_BG,
                border_color=Theme.INPUT_BORDER,
                text_color=Theme.TEXT_PRIMARY,
                dropdown_fg_color=Theme.CARD_BG,
                dropdown_text_color=Theme.TEXT_PRIMARY,
                command=self._on_screen_mirror_monitor_picked
            )
            current_choice = mon_options[0]
            for mo in mon_options:
                if getattr(w, "screen_index", "") and (w.screen_index.lower() in mo.lower() or mo.lower().startswith(w.screen_index.lower())):
                    current_choice = mo
                    break
            combo_mon.set(current_choice)
            combo_mon.pack(side="left", fill="x", expand=True, padx=(0, 4))

            btn_ref_mon = ctk.CTkButton(
                row_mon, text="↻ Refresh", width=60, height=24,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                corner_radius=4,
                command=lambda: self._refresh_screen_mirror_monitors(combo_mon)
            )
            btn_ref_mon.pack(side="right")

            grid_mon = ctk.CTkFrame(pills_frame, fg_color="transparent")
            grid_mon.pack(fill="x", padx=4, pady=4)
            for i, m in enumerate(monitors):
                btn_m = ctk.CTkButton(
                    grid_mon, text=f"Screen {m['index']}{' (Pri)' if m['is_primary'] else ''}",
                    width=75, height=22, font=ctk.CTkFont(size=9),
                    fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                    corner_radius=4,
                    command=lambda lbl_m=m["label"]: self._on_screen_mirror_monitor_picked(lbl_m)
                )
                btn_m.grid(row=i // 2, column=i % 2, padx=2, pady=2, sticky="ew")
                grid_mon.grid_columnconfigure(i % 2, weight=1)

        # Section B: Specific App Quick Picker
        elif w.source_mode == "specific_app":
            lbl = ctk.CTkLabel(
                pills_frame, text="Active Windows Picker:",
                font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
            )
            lbl.pack(anchor="w", padx=6, pady=(4, 2))

            row_picker = ctk.CTkFrame(pills_frame, fg_color="transparent")
            row_picker.pack(fill="x", padx=4, pady=3)

            windows = engine.list_open_windows(force_refresh=False)
            app_names = [item["display_name"] for item in windows]
            if not app_names:
                app_names = ["(No visible windows detected)"]

            combo_app = ctk.CTkComboBox(
                row_picker,
                values=app_names,
                height=24,
                font=ctk.CTkFont(size=10),
                fg_color=Theme.INPUT_BG,
                border_color=Theme.INPUT_BORDER,
                text_color=Theme.TEXT_PRIMARY,
                dropdown_fg_color=Theme.CARD_BG,
                dropdown_text_color=Theme.TEXT_PRIMARY,
                command=self._on_screen_mirror_app_picked
            )
            matched = False
            for an in app_names:
                if w.app_title and (w.app_title.lower() in an.lower() or an.lower().startswith(w.app_title.lower())):
                    combo_app.set(an)
                    matched = True
                    break
            if not matched:
                combo_app.set(w.app_title or app_names[0])
            combo_app.pack(side="left", fill="x", expand=True, padx=(0, 4))

            btn_refresh = ctk.CTkButton(
                row_picker, text="↻ Refresh", width=60, height=24,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                corner_radius=4,
                command=lambda: self._refresh_screen_mirror_apps(combo_app)
            )
            btn_refresh.pack(side="right")

        # Section B: Area Presets (if specific_area)
        elif w.source_mode == "specific_area":
            lbl = ctk.CTkLabel(
                pills_frame, text="Quick Area Presets:",
                font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
            )
            lbl.pack(anchor="w", padx=6, pady=(4, 2))

            area_grid = ctk.CTkFrame(pills_frame, fg_color="transparent")
            area_grid.pack(fill="x", padx=4, pady=4)

            presets = [
                ("Center 640x360", 640, 360, 640, 360),
                ("Top-Left 400x200", 0, 0, 400, 200),
                ("Top-Right 400x200", 1520, 0, 400, 200),
                ("Full 1080p", 0, 0, 1920, 1080)
            ]
            for i, (name, ax, ay, aw, ah) in enumerate(presets):
                btn = ctk.CTkButton(
                    area_grid, text=name, width=80, height=22, font=ctk.CTkFont(size=9),
                    fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                    corner_radius=4,
                    command=lambda x=ax, y=ay, w_=aw, h_=ah: self._set_screen_mirror_area(x, y, w_, h_)
                )
                btn.grid(row=i // 2, column=i % 2, padx=2, pady=2, sticky="ew")
                area_grid.grid_columnconfigure(i % 2, weight=1)

        # Section C: Contrast Shortcuts
        lbl_c = ctk.CTkLabel(
            pills_frame, text="Contrast Presets:",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=Theme.ACCENT
        )
        lbl_c.pack(anchor="w", padx=6, pady=(6, 2))

        c_grid = ctk.CTkFrame(pills_frame, fg_color="transparent")
        c_grid.pack(fill="x", padx=4, pady=4)

        c_presets = [
            ("Auto (Otsu)", "auto", 128),
            ("Low (70)", "manual", 70),
            ("Mid (128)", "manual", 128),
            ("High (180)", "manual", 180)
        ]
        for i, (cname, cmode, cval) in enumerate(c_presets):
            btn = ctk.CTkButton(
                c_grid, text=cname, width=50, height=20, font=ctk.CTkFont(size=9),
                fg_color=Theme.BTN_BG, hover_color=Theme.BTN_HOVER, text_color=Theme.BTN_TEXT,
                corner_radius=4,
                command=lambda m=cmode, v=cval: self._set_screen_mirror_contrast(m, v)
            )
            btn.grid(row=i // 2, column=i % 2, padx=2, pady=2, sticky="ew")
            c_grid.grid_columnconfigure(i % 2, weight=1)

    def _on_screen_mirror_monitor_picked(self, choice: str):
        if isinstance(self.selected_widget, ScreenMirrorWidget):
            self.selected_widget.screen_index = choice
            self.template_mgr.save_to_file()
            self.refresh_inspector()
            self.on_layout_modified()

    def _refresh_screen_mirror_monitors(self, combo_box: ctk.CTkComboBox):
        from core.screen_mirror_engine import get_screen_mirror_engine
        engine = get_screen_mirror_engine()
        monitors = engine.list_monitors()
        mon_options = [m["label"] for m in monitors] + ["All Displays (Combined Desktop)"]
        combo_box.configure(values=mon_options)
        if mon_options:
            combo_box.set(mon_options[0])
            self._on_screen_mirror_monitor_picked(mon_options[0])

    def _on_screen_mirror_app_picked(self, choice: str):
        if isinstance(self.selected_widget, ScreenMirrorWidget):
            clean_title = choice.split(" [")[0].strip() if " [" in choice else choice.strip()
            self.selected_widget.app_title = clean_title
            self.template_mgr.save_to_file()
            self.refresh_inspector()
            self.on_layout_modified()

    def _refresh_screen_mirror_apps(self, combo_box: ctk.CTkComboBox):
        from core.screen_mirror_engine import get_screen_mirror_engine
        engine = get_screen_mirror_engine()
        windows = engine.list_open_windows(force_refresh=True)
        app_names = [item["display_name"] for item in windows]
        if not app_names:
            app_names = ["(No visible windows detected)"]
        combo_box.configure(values=app_names)
        if app_names:
            combo_box.set(app_names[0])
            self._on_screen_mirror_app_picked(app_names[0])

    def _set_screen_mirror_area(self, x: int, y: int, w: int, h: int):
        if isinstance(self.selected_widget, ScreenMirrorWidget):
            self.selected_widget.area_x = x
            self.selected_widget.area_y = y
            self.selected_widget.area_w = w
            self.selected_widget.area_h = h
            self.template_mgr.save_to_file()
            self.refresh_inspector()
            self.on_layout_modified()

    def _set_screen_mirror_contrast(self, mode: str, val: int):
        if isinstance(self.selected_widget, ScreenMirrorWidget):
            self.selected_widget.contrast_mode = mode
            self.selected_widget.contrast_val = val
            self.template_mgr.save_to_file()
            self.refresh_inspector()
            self.on_layout_modified()

    def _on_property_changed(self, prop_name: str, val: Any):
        if self.selected_widget:
            setattr(self.selected_widget, prop_name, val)
            self.template_mgr.save_to_file()
            self.on_layout_modified()
