"""
ClickStorm - A polished, configurable auto clicker for Windows.
Modern dark UI with CustomTkinter.
"""

import math
import os
import random
import sys
import threading
import time
import tkinter as tk

import customtkinter as ctk
from pynput.mouse import Button as MouseButton, Controller as MouseController
from pynput.keyboard import Listener as KeyboardListener, Key, KeyCode
import pystray
from PIL import Image, ImageDraw

# ── Constants ─────────────────────────────────────────────────────────────

CLICK_BUTTONS = ["Left", "Right", "Middle"]
CLICK_MODES = ["Fixed Interval", "Random Interval", "Burst"]
LOCATION_MODES = ["At Cursor", "Fixed Position", "Random in Area"]

MOUSE_BUTTON_MAP = {
    "Left": MouseButton.left,
    "Right": MouseButton.right,
    "Middle": MouseButton.middle,
}

SPECIAL_KEYS = {
    "f1": Key.f1, "f2": Key.f2, "f3": Key.f3, "f4": Key.f4,
    "f5": Key.f5, "f6": Key.f6, "f7": Key.f7, "f8": Key.f8,
    "f9": Key.f9, "f10": Key.f10, "f11": Key.f11, "f12": Key.f12,
    "pause": Key.pause, "scroll_lock": Key.scroll_lock,
    "insert": Key.insert, "home": Key.home, "end": Key.end,
    "page_up": Key.page_up, "page_down": Key.page_down,
}

# Catppuccin Mocha
COL_BASE = "#1e1e2e"
COL_MANTLE = "#181825"
COL_CRUST = "#11111b"
COL_SURFACE0 = "#313244"
COL_SURFACE1 = "#45475a"
COL_SURFACE2 = "#585b70"
COL_TEXT = "#cdd6f4"
COL_SUBTEXT = "#a6adc8"
COL_BLUE = "#89b4fa"
COL_GREEN = "#a6e3a1"
COL_RED = "#f38ba8"
COL_PEACH = "#fab387"
COL_YELLOW = "#f9e2af"
COL_MAUVE = "#cba6f7"
COL_TEAL = "#94e2d5"
COL_SKY = "#89dceb"
COL_LAVENDER = "#b4befe"


def parse_hotkey(name: str):
    name = name.strip().lower().replace(" ", "_")
    if name in SPECIAL_KEYS:
        return SPECIAL_KEYS[name]
    if len(name) == 1:
        return KeyCode.from_char(name)
    return None


def create_tray_icon(color: str, size: int = 64) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, size - 4, size - 4], fill=color, outline="white", width=2)
    # Click pointer
    cx, cy = size // 2, size // 2
    d.polygon(
        [(cx - 6, cy - 10), (cx - 6, cy + 4), (cx - 2, cy + 1), (cx + 1, cy + 7),
         (cx + 4, cy + 6), (cx + 1, cy), (cx + 5, cy - 1), (cx - 6, cy - 10)],
        fill="white"
    )
    return img


# ── Area selector overlay ─────────────────────────────────────────────────

class AreaSelector:
    """Full-screen overlay to drag-select a rectangle."""

    def __init__(self, on_selected):
        self.on_selected = on_selected
        self._start = None
        self._rect_id = None

        self.overlay = tk.Toplevel()
        self.overlay.attributes("-fullscreen", True)
        self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", 0.25)
        self.overlay.configure(bg="black")
        self.overlay.config(cursor="crosshair")

        self.canvas = tk.Canvas(self.overlay, highlightthickness=0, bg="black")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.create_text(
            self.overlay.winfo_screenwidth() // 2, 40,
            text="Click and drag to select click area  |  Right-click or Escape to cancel",
            fill="white", font=("Segoe UI", 16, "bold")
        )

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>", self._cancel)
        self.overlay.bind("<Escape>", self._cancel)

    def _on_press(self, event):
        self._start = (event.x, event.y)
        if self._rect_id:
            self.canvas.delete(self._rect_id)
        self._rect_id = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="#89b4fa", width=3, dash=(6, 4)
        )

    def _on_drag(self, event):
        if self._start and self._rect_id:
            self.canvas.coords(self._rect_id, self._start[0], self._start[1], event.x, event.y)

    def _on_release(self, event):
        if not self._start:
            return
        x1, y1 = self._start
        x2, y2 = event.x, event.y
        left, top = min(x1, x2), min(y1, y2)
        w, h = abs(x2 - x1), abs(y2 - y1)
        self.overlay.destroy()
        if w > 10 and h > 10:
            self.on_selected((left, top, w, h))
        else:
            self.on_selected(None)

    def _cancel(self, event=None):
        self.overlay.destroy()
        self.on_selected(None)


# ── Position picker overlay ───────────────────────────────────────────────

class PositionPicker:
    """Full-screen overlay to click a single point."""

    def __init__(self, on_selected):
        self.on_selected = on_selected

        self.overlay = tk.Toplevel()
        self.overlay.attributes("-fullscreen", True)
        self.overlay.attributes("-topmost", True)
        self.overlay.attributes("-alpha", 0.25)
        self.overlay.configure(bg="black")
        self.overlay.config(cursor="crosshair")

        self.canvas = tk.Canvas(self.overlay, highlightthickness=0, bg="black")
        self.canvas.pack(fill="both", expand=True)

        self.canvas.create_text(
            self.overlay.winfo_screenwidth() // 2, 40,
            text="Click to set the fixed click position  |  Right-click or Escape to cancel",
            fill="white", font=("Segoe UI", 16, "bold")
        )

        self.canvas.bind("<ButtonPress-1>", self._on_click)
        self.canvas.bind("<ButtonPress-3>", self._cancel)
        self.overlay.bind("<Escape>", self._cancel)

    def _on_click(self, event):
        self.overlay.destroy()
        self.on_selected((event.x, event.y))

    def _cancel(self, event=None):
        self.overlay.destroy()
        self.on_selected(None)


# ── Clicker engine ────────────────────────────────────────────────────────

class ClickerEngine:
    def __init__(self):
        self.mouse = MouseController()
        self.active = False
        self.button = "Left"
        self.double_click = False
        self.click_mode = "Fixed Interval"
        self.interval_ms = 100       # for fixed
        self.interval_min_ms = 50    # for random
        self.interval_max_ms = 200   # for random
        self.burst_count = 5         # clicks per burst
        self.burst_delay_ms = 30     # between clicks in burst
        self.burst_pause_ms = 1000   # between bursts
        self.location_mode = "At Cursor"
        self.fixed_pos = None        # (x, y)
        self.area = None             # (x, y, w, h)
        self.click_limit = 0         # 0 = unlimited
        self.hold_mode = False       # hold hotkey to click
        self.total_clicks = 0
        self._thread = None
        self._stop_event = threading.Event()
        self._start_time = 0
        self.on_status_change = None
        self.on_click_update = None

    def start(self):
        if self.active:
            return
        self.active = True
        self.total_clicks = 0
        self._stop_event.clear()
        self._start_time = time.time()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        if self.on_status_change:
            self.on_status_change(True)

    def stop(self):
        if not self.active:
            return
        self.active = False
        self._stop_event.set()
        if self.on_status_change:
            self.on_status_change(False)

    def toggle(self):
        if self.active:
            self.stop()
        else:
            self.start()

    def elapsed_seconds(self):
        if not self.active:
            return 0
        return time.time() - self._start_time

    def _do_click(self):
        btn = MOUSE_BUTTON_MAP.get(self.button, MouseButton.left)

        # Move to target location
        if self.location_mode == "Fixed Position" and self.fixed_pos:
            self.mouse.position = self.fixed_pos
        elif self.location_mode == "Random in Area" and self.area:
            ax, ay, aw, ah = self.area
            rx = random.randint(ax, ax + aw)
            ry = random.randint(ay, ay + ah)
            self.mouse.position = (rx, ry)

        try:
            if self.double_click:
                self.mouse.click(btn, 2)
            else:
                self.mouse.click(btn, 1)
        except Exception:
            pass

        self.total_clicks += 1
        if self.on_click_update:
            self.on_click_update(self.total_clicks)

    def _run(self):
        while not self._stop_event.is_set():
            # Check click limit
            if self.click_limit > 0 and self.total_clicks >= self.click_limit:
                self.stop()
                break

            if self.click_mode == "Fixed Interval":
                self._do_click()
                self._stop_event.wait(self.interval_ms / 1000.0)

            elif self.click_mode == "Random Interval":
                self._do_click()
                lo = self.interval_min_ms / 1000.0
                hi = self.interval_max_ms / 1000.0
                self._stop_event.wait(random.uniform(lo, hi))

            elif self.click_mode == "Burst":
                for _ in range(self.burst_count):
                    if self._stop_event.is_set():
                        break
                    if self.click_limit > 0 and self.total_clicks >= self.click_limit:
                        self.stop()
                        return
                    self._do_click()
                    self._stop_event.wait(self.burst_delay_ms / 1000.0)
                self._stop_event.wait(self.burst_pause_ms / 1000.0)


# ── GUI ───────────────────────────────────────────────────────────────────

class AutoClickerApp:
    def __init__(self):
        self.engine = ClickerEngine()
        self.engine.on_status_change = self._on_status_change
        self.engine.on_click_update = self._on_click_update
        self.toggle_hotkey = parse_hotkey("f6")
        self.toggle_hotkey_name = "F6"
        self.hold_hotkey = parse_hotkey("f7")
        self.hold_hotkey_name = "F7"
        self.tray_icon = None
        self._recording_hotkey = None  # None, "toggle", or "hold"
        self._hold_active = False
        self._build_ui()
        self._start_hotkey_listener()
        self._tick_stats()

    def _build_ui(self):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("ClickStorm")
        self.root.geometry("440x900")
        self.root.resizable(False, True)
        self.root.minsize(440, 600)
        self.root.configure(fg_color=COL_BASE)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.ico")
        if os.path.exists(icon_path):
            self.root.iconbitmap(icon_path)

        # ── Header ────────────────────────────────────────────────────────
        header = ctk.CTkFrame(self.root, fg_color=COL_MANTLE, corner_radius=0)
        header.pack(fill="x")

        ctk.CTkLabel(header, text="ClickStorm", font=("Segoe UI", 22, "bold"),
                      text_color=COL_LAVENDER).pack(pady=(14, 2))

        self.status_label = ctk.CTkLabel(header, text="IDLE", font=("Segoe UI", 13, "bold"),
                                          text_color=COL_SUBTEXT)
        self.status_label.pack(pady=(0, 4))

        # Stats row
        stats_frame = ctk.CTkFrame(header, fg_color="transparent")
        stats_frame.pack(pady=(0, 10))

        self.clicks_label = ctk.CTkLabel(stats_frame, text="Clicks: 0", font=("Segoe UI", 11),
                                          text_color=COL_SUBTEXT)
        self.clicks_label.pack(side="left", padx=12)

        self.cps_label = ctk.CTkLabel(stats_frame, text="CPS: 0", font=("Segoe UI", 11),
                                       text_color=COL_SUBTEXT)
        self.cps_label.pack(side="left", padx=12)

        self.timer_label = ctk.CTkLabel(stats_frame, text="", font=("Segoe UI", 11),
                                         text_color=COL_SUBTEXT)
        self.timer_label.pack(side="left", padx=12)

        # ── Toggle button ─────────────────────────────────────────────────
        self.toggle_btn = ctk.CTkButton(
            self.root, text=f"Start  ({self.toggle_hotkey_name})", height=50,
            font=("Segoe UI", 15, "bold"), corner_radius=10,
            fg_color=COL_GREEN, hover_color="#81d694", text_color=COL_BASE,
            command=self._toggle
        )
        self.toggle_btn.pack(fill="x", padx=20, pady=(14, 10))

        # ── Scrollable content ────────────────────────────────────────────
        content = ctk.CTkScrollableFrame(self.root, fg_color="transparent",
                                          scrollbar_button_color=COL_SURFACE1,
                                          scrollbar_button_hover_color=COL_BLUE)
        content.pack(fill="both", expand=True, padx=20, pady=(0, 10))

        # ── Click settings card ───────────────────────────────────────────
        card1 = self._make_card(content)

        # Button
        self._add_label(card1, "Mouse Button")
        btn_row = ctk.CTkFrame(card1, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 8))

        self.button_var = ctk.StringVar(value="Left")
        for i, name in enumerate(CLICK_BUTTONS):
            ctk.CTkRadioButton(
                btn_row, text=name, variable=self.button_var, value=name,
                font=("Segoe UI", 11), text_color=COL_TEXT,
                fg_color=COL_BLUE, hover_color=COL_BLUE,
                border_color=COL_SURFACE2,
                command=self._update_engine
            ).pack(side="left", padx=(0, 16))

        # Double click
        self.double_click_var = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            card1, text="Double-click", variable=self.double_click_var,
            font=("Segoe UI", 11), text_color=COL_TEXT,
            fg_color=COL_MAUVE, hover_color=COL_MAUVE,
            command=self._update_engine
        ).pack(anchor="w", pady=(0, 8))

        # Click mode
        self._add_label(card1, "Click Mode")
        self.mode_var = ctk.StringVar(value="Fixed Interval")
        self.mode_menu = ctk.CTkOptionMenu(
            card1, variable=self.mode_var, values=CLICK_MODES,
            fg_color=COL_SURFACE1, button_color=COL_BLUE, button_hover_color="#7ba4ea",
            dropdown_fg_color=COL_SURFACE0, dropdown_hover_color=COL_SURFACE1,
            text_color=COL_TEXT, width=200, command=self._on_mode_change
        )
        self.mode_menu.pack(fill="x", pady=(0, 10))

        # ── Interval settings (dynamic frame) ────────────────────────────
        self.interval_frame = ctk.CTkFrame(card1, fg_color="transparent")
        self.interval_frame.pack(fill="x", pady=(0, 4))
        self._build_interval_widgets()

        # ── Timing card ───────────────────────────────────────────────────
        card2 = self._make_card(content)

        # Click limit
        self._add_label(card2, "Click Limit (0 = unlimited)")
        limit_row = ctk.CTkFrame(card2, fg_color="transparent")
        limit_row.pack(fill="x", pady=(0, 8))
        self.limit_var = tk.StringVar(value="0")
        ctk.CTkEntry(
            limit_row, textvariable=self.limit_var, width=100,
            fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
        ).pack(side="left")
        ctk.CTkLabel(limit_row, text="clicks", font=("Segoe UI", 11),
                      text_color=COL_SUBTEXT).pack(side="left", padx=8)

        # (Hold mode is controlled by a separate hotkey now)

        # ── Location card ─────────────────────────────────────────────────
        card3 = self._make_card(content)

        self._add_label(card3, "Click Location")
        self.loc_var = ctk.StringVar(value="At Cursor")
        self.loc_menu = ctk.CTkOptionMenu(
            card3, variable=self.loc_var, values=LOCATION_MODES,
            fg_color=COL_SURFACE1, button_color=COL_TEAL, button_hover_color="#7bd0c3",
            dropdown_fg_color=COL_SURFACE0, dropdown_hover_color=COL_SURFACE1,
            text_color=COL_TEXT, width=200, command=self._on_location_change
        )
        self.loc_menu.pack(fill="x", pady=(0, 8))

        self.loc_info_label = ctk.CTkLabel(
            card3, text="Clicks wherever the cursor is",
            font=("Segoe UI", 11), text_color=COL_SUBTEXT, anchor="w"
        )
        self.loc_info_label.pack(fill="x", pady=(0, 6))

        # Location buttons (hidden until needed)
        self.loc_btn_frame = ctk.CTkFrame(card3, fg_color="transparent")
        self.loc_btn_frame.pack(fill="x", pady=(0, 4))

        self.pick_pos_btn = ctk.CTkButton(
            self.loc_btn_frame, text="Pick Position", height=32, corner_radius=6,
            fg_color=COL_TEAL, hover_color="#7bd0c3", text_color=COL_BASE,
            font=("Segoe UI", 11, "bold"), command=self._pick_position
        )
        self.pick_area_btn = ctk.CTkButton(
            self.loc_btn_frame, text="Select Area", height=32, corner_radius=6,
            fg_color=COL_TEAL, hover_color="#7bd0c3", text_color=COL_BASE,
            font=("Segoe UI", 11, "bold"), command=self._pick_area
        )

        # ── Hotkeys card ──────────────────────────────────────────────────
        card4 = self._make_card(content)
        self._add_label(card4, "Hotkeys")

        # Toggle hotkey row
        toggle_hk_row = ctk.CTkFrame(card4, fg_color="transparent")
        toggle_hk_row.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(toggle_hk_row, text="Toggle", font=("Segoe UI", 11),
                      text_color=COL_SUBTEXT, width=50).pack(side="left")

        self.toggle_hotkey_btn = ctk.CTkButton(
            toggle_hk_row, text="Change", width=72, height=28, corner_radius=6,
            fg_color=COL_SURFACE1, hover_color=COL_BLUE, text_color=COL_TEXT,
            font=("Segoe UI", 10), command=lambda: self._start_hotkey_record("toggle")
        )
        self.toggle_hotkey_btn.pack(side="right")

        self.toggle_hotkey_display = ctk.CTkLabel(
            toggle_hk_row, text=self.toggle_hotkey_name, font=("Segoe UI", 15, "bold"),
            text_color=COL_GREEN
        )
        self.toggle_hotkey_display.pack(side="right", padx=10)

        ctk.CTkLabel(toggle_hk_row, text="Press to start/stop clicking",
                      font=("Segoe UI", 10), text_color=COL_SURFACE2).pack(side="left", padx=(8, 0))

        # Hold hotkey row
        hold_hk_row = ctk.CTkFrame(card4, fg_color="transparent")
        hold_hk_row.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(hold_hk_row, text="Hold", font=("Segoe UI", 11),
                      text_color=COL_SUBTEXT, width=50).pack(side="left")

        self.hold_hotkey_btn = ctk.CTkButton(
            hold_hk_row, text="Change", width=72, height=28, corner_radius=6,
            fg_color=COL_SURFACE1, hover_color=COL_PEACH, text_color=COL_TEXT,
            font=("Segoe UI", 10), command=lambda: self._start_hotkey_record("hold")
        )
        self.hold_hotkey_btn.pack(side="right")

        self.hold_hotkey_display = ctk.CTkLabel(
            hold_hk_row, text=self.hold_hotkey_name, font=("Segoe UI", 15, "bold"),
            text_color=COL_PEACH
        )
        self.hold_hotkey_display.pack(side="right", padx=10)

        ctk.CTkLabel(hold_hk_row, text="Hold to click, release to stop",
                      font=("Segoe UI", 10), text_color=COL_SURFACE2).pack(side="left", padx=(8, 0))

        # ── Bottom bar ────────────────────────────────────────────────────
        bottom = ctk.CTkFrame(content, fg_color="transparent")
        bottom.pack(fill="x", pady=(6, 4))

        ctk.CTkButton(
            bottom, text="Minimize to Tray", width=130, height=30, corner_radius=6,
            fg_color=COL_SURFACE1, hover_color=COL_SURFACE0, text_color=COL_SUBTEXT,
            font=("Segoe UI", 11), command=self._minimize_to_tray
        ).pack(side="right")

    # ── Helpers ───────────────────────────────────────────────────────────

    def _make_card(self, parent):
        card = ctk.CTkFrame(parent, fg_color=COL_SURFACE0, corner_radius=10)
        card.pack(fill="x", pady=(0, 10))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)
        return inner

    def _add_label(self, parent, text):
        ctk.CTkLabel(parent, text=text, font=("Segoe UI", 12, "bold"),
                      text_color=COL_SUBTEXT, anchor="w").pack(fill="x", pady=(2, 4))

    # ── Interval widgets (rebuilt on mode change) ─────────────────────────

    def _build_interval_widgets(self):
        for w in self.interval_frame.winfo_children():
            w.destroy()

        mode = self.mode_var.get()

        if mode == "Fixed Interval":
            self._add_label(self.interval_frame, "Interval (ms)")
            row = ctk.CTkFrame(self.interval_frame, fg_color="transparent")
            row.pack(fill="x", pady=(0, 4))
            self.interval_var = tk.StringVar(value="100")
            ctk.CTkEntry(
                row, textvariable=self.interval_var, width=100,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(row, text="ms between clicks", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=8)

        elif mode == "Random Interval":
            self._add_label(self.interval_frame, "Interval Range (ms)")
            row = ctk.CTkFrame(self.interval_frame, fg_color="transparent")
            row.pack(fill="x", pady=(0, 4))
            self.interval_min_var = tk.StringVar(value="50")
            self.interval_max_var = tk.StringVar(value="200")
            ctk.CTkEntry(
                row, textvariable=self.interval_min_var, width=80,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(row, text="to", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=6)
            ctk.CTkEntry(
                row, textvariable=self.interval_max_var, width=80,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(row, text="ms", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=6)

        elif mode == "Burst":
            self._add_label(self.interval_frame, "Burst Settings")
            r1 = ctk.CTkFrame(self.interval_frame, fg_color="transparent")
            r1.pack(fill="x", pady=(0, 4))
            self.burst_count_var = tk.StringVar(value="5")
            ctk.CTkEntry(
                r1, textvariable=self.burst_count_var, width=70,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(r1, text="clicks per burst", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=8)

            r2 = ctk.CTkFrame(self.interval_frame, fg_color="transparent")
            r2.pack(fill="x", pady=(0, 4))
            self.burst_delay_var = tk.StringVar(value="30")
            ctk.CTkEntry(
                r2, textvariable=self.burst_delay_var, width=70,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(r2, text="ms between clicks in burst", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=8)

            r3 = ctk.CTkFrame(self.interval_frame, fg_color="transparent")
            r3.pack(fill="x", pady=(0, 4))
            self.burst_pause_var = tk.StringVar(value="1000")
            ctk.CTkEntry(
                r3, textvariable=self.burst_pause_var, width=70,
                fg_color=COL_SURFACE1, border_color=COL_SURFACE1, text_color=COL_TEXT
            ).pack(side="left")
            ctk.CTkLabel(r3, text="ms pause between bursts", font=("Segoe UI", 11),
                          text_color=COL_SUBTEXT).pack(side="left", padx=8)

    def _on_mode_change(self, _):
        self._build_interval_widgets()
        self._update_engine()

    # ── Location ──────────────────────────────────────────────────────────

    def _on_location_change(self, _):
        mode = self.loc_var.get()
        # Hide all buttons first
        self.pick_pos_btn.pack_forget()
        self.pick_area_btn.pack_forget()

        if mode == "At Cursor":
            self.loc_info_label.configure(text="Clicks wherever the cursor is")
            self.engine.fixed_pos = None
            self.engine.area = None
        elif mode == "Fixed Position":
            pos = self.engine.fixed_pos
            if pos:
                self.loc_info_label.configure(text=f"Clicking at ({pos[0]}, {pos[1]})")
            else:
                self.loc_info_label.configure(text="No position set — pick one below")
            self.pick_pos_btn.pack(side="left", fill="x", expand=True)
        elif mode == "Random in Area":
            area = self.engine.area
            if area:
                ax, ay, aw, ah = area
                self.loc_info_label.configure(text=f"Random clicks in {aw}x{ah} area at ({ax}, {ay})")
            else:
                self.loc_info_label.configure(text="No area set — select one below")
            self.pick_area_btn.pack(side="left", fill="x", expand=True)

        self._update_engine()

    def _pick_position(self):
        self.root.withdraw()
        self.root.after(300, lambda: PositionPicker(self._on_position_picked))

    def _on_position_picked(self, pos):
        self.root.deiconify()
        if pos:
            self.engine.fixed_pos = pos
            self.loc_info_label.configure(
                text=f"Clicking at ({pos[0]}, {pos[1]})", text_color=COL_TEAL
            )

    def _pick_area(self):
        self.root.withdraw()
        self.root.after(300, lambda: AreaSelector(self._on_area_picked))

    def _on_area_picked(self, area):
        self.root.deiconify()
        if area:
            self.engine.area = area
            ax, ay, aw, ah = area
            self.loc_info_label.configure(
                text=f"Random clicks in {aw}x{ah} area at ({ax}, {ay})", text_color=COL_TEAL
            )

    # ── Engine sync ───────────────────────────────────────────────────────

    def _update_engine(self, *_):
        e = self.engine
        e.button = self.button_var.get()
        e.double_click = self.double_click_var.get()
        e.click_mode = self.mode_var.get()
        e.location_mode = self.loc_var.get()

        try:
            e.click_limit = max(0, int(self.limit_var.get()))
        except (ValueError, tk.TclError):
            e.click_limit = 0

        mode = self.mode_var.get()
        try:
            if mode == "Fixed Interval":
                e.interval_ms = max(1, int(self.interval_var.get()))
            elif mode == "Random Interval":
                e.interval_min_ms = max(1, int(self.interval_min_var.get()))
                e.interval_max_ms = max(e.interval_min_ms, int(self.interval_max_var.get()))
            elif mode == "Burst":
                e.burst_count = max(1, int(self.burst_count_var.get()))
                e.burst_delay_ms = max(1, int(self.burst_delay_var.get()))
                e.burst_pause_ms = max(1, int(self.burst_pause_var.get()))
        except (ValueError, tk.TclError, AttributeError):
            pass

    # ── Toggle ────────────────────────────────────────────────────────────

    def _toggle(self):
        self._update_engine()
        self.engine.toggle()

    def _on_status_change(self, active: bool):
        def _update():
            if active:
                self.status_label.configure(text="CLICKING", text_color=COL_GREEN)
                self.toggle_btn.configure(
                    text=f"Stop  ({self.toggle_hotkey_name})",
                    fg_color=COL_RED, hover_color="#e07080"
                )
                self._update_tray_icon(True)
            else:
                self.status_label.configure(text="IDLE", text_color=COL_SUBTEXT)
                self.toggle_btn.configure(
                    text=f"Start  ({self.toggle_hotkey_name})",
                    fg_color=COL_GREEN, hover_color="#81d694"
                )
                self._update_tray_icon(False)
        self.root.after(0, _update)

    def _on_click_update(self, count):
        def _update():
            self.clicks_label.configure(text=f"Clicks: {count:,}")
        self.root.after(0, _update)

    # ── Stats ticker ──────────────────────────────────────────────────────

    def _tick_stats(self):
        if self.engine.active:
            elapsed = self.engine.elapsed_seconds()
            m, s = divmod(int(elapsed), 60)
            h, m = divmod(m, 60)
            if h > 0:
                self.timer_label.configure(text=f"{h}h {m:02d}m {s:02d}s")
            else:
                self.timer_label.configure(text=f"{m}m {s:02d}s")
            if elapsed > 0:
                cps = self.engine.total_clicks / elapsed
                self.cps_label.configure(text=f"CPS: {cps:.1f}")
        else:
            self.timer_label.configure(text="")
        self.root.after(500, self._tick_stats)

    # ── Hotkey listener ───────────────────────────────────────────────────

    def _start_hotkey_listener(self):
        def on_press(key):
            if self._recording_hotkey:
                self._finish_hotkey_record(key)
                return
            # Toggle hotkey
            if key == self.toggle_hotkey:
                self.root.after(0, self._toggle)
            # Hold hotkey
            elif key == self.hold_hotkey and not self._hold_active:
                self._hold_active = True
                self.root.after(0, self._start_hold)

        def on_release(key):
            if key == self.hold_hotkey and self._hold_active:
                self._hold_active = False
                self.root.after(0, self._stop_hold)

        self._kb_listener = KeyboardListener(on_press=on_press, on_release=on_release)
        self._kb_listener.daemon = True
        self._kb_listener.start()

    def _start_hold(self):
        self._update_engine()
        if not self.engine.active:
            self.engine.start()

    def _stop_hold(self):
        if self.engine.active:
            self.engine.stop()

    def _start_hotkey_record(self, which):
        """which is 'toggle' or 'hold'"""
        self._recording_hotkey = which
        if which == "toggle":
            self.toggle_hotkey_btn.configure(text="Press key...")
            self.toggle_hotkey_display.configure(text="...", text_color=COL_YELLOW)
        else:
            self.hold_hotkey_btn.configure(text="Press key...")
            self.hold_hotkey_display.configure(text="...", text_color=COL_YELLOW)

    def _finish_hotkey_record(self, key):
        which = self._recording_hotkey
        self._recording_hotkey = None

        if isinstance(key, Key):
            name = key.name.upper().replace("_", " ")
        elif isinstance(key, KeyCode) and key.char:
            name = key.char.upper()
        else:
            name = str(key).upper()

        if which == "toggle":
            self.toggle_hotkey = key
            self.toggle_hotkey_name = name
            self.root.after(0, lambda: self._apply_toggle_hotkey_display(name))
        else:
            self.hold_hotkey = key
            self.hold_hotkey_name = name
            self.root.after(0, lambda: self._apply_hold_hotkey_display(name))

    def _apply_toggle_hotkey_display(self, name):
        self.toggle_hotkey_display.configure(text=name, text_color=COL_GREEN)
        self.toggle_hotkey_btn.configure(text="Change")
        if self.engine.active:
            self.toggle_btn.configure(text=f"Stop  ({name})")
        else:
            self.toggle_btn.configure(text=f"Start  ({name})")

    def _apply_hold_hotkey_display(self, name):
        self.hold_hotkey_display.configure(text=name, text_color=COL_PEACH)
        self.hold_hotkey_btn.configure(text="Change")

    # ── System tray ───────────────────────────────────────────────────────

    def _minimize_to_tray(self):
        self.root.withdraw()
        color = COL_GREEN if self.engine.active else COL_RED
        menu = pystray.Menu(
            pystray.MenuItem("Show", self._restore_from_tray, default=True),
            pystray.MenuItem("Toggle", lambda: self.root.after(0, self._toggle)),
            pystray.MenuItem("Quit", self._quit_from_tray),
        )
        self.tray_icon = pystray.Icon("ClickStorm", create_tray_icon(color), "ClickStorm", menu)
        threading.Thread(target=self.tray_icon.run, daemon=True).start()

    def _restore_from_tray(self, *_):
        if self.tray_icon:
            self.tray_icon.stop()
            self.tray_icon = None
        self.root.after(0, self.root.deiconify)

    def _quit_from_tray(self, *_):
        self.engine.stop()
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.after(0, self.root.destroy)

    def _update_tray_icon(self, active: bool):
        if self.tray_icon:
            self.tray_icon.icon = create_tray_icon(COL_GREEN if active else COL_RED)

    def _on_close(self):
        self.engine.stop()
        if self.tray_icon:
            self.tray_icon.stop()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    app = AutoClickerApp()
    app.run()
