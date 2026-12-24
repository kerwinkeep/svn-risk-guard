"""Shared Obsidian Slate design system and minimalist widget kit for SVN Risk Guard."""
import ctypes
import sys
import tkinter as tk
from tkinter import ttk

# ==================== Design Tokens ====================

BG_APP = "#0B0F17"
BG_CONTENT = "#0F1520"
BG_SURFACE = "#151D2B"
BG_SURFACE_ALT = "#1B2536"
BG_HOVER = "#233046"
BG_INPUT = "#101723"
BG_CODE = "#0A0E16"

BORDER_SUBTLE = "#1E293B"
BORDER_STRONG = "#30415C"

TEXT_PRIMARY = "#F1F5F9"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"

ACCENT = "#38BDF8"
ACCENT_SOLID = "#0EA5E9"
ACCENT_HOVER = "#0284C7"
ACCENT_SOFT = "#122A3D"
ACCENT_BORDER = "#1D4D6B"

SUCCESS = "#34D399"
SUCCESS_SOFT = "#0F2922"

WARNING = "#FBBF24"
WARNING_SOFT = "#2B2110"

DANGER = "#F87171"
DANGER_SOLID = "#DC2626"
DANGER_HOVER = "#B91C1C"
DANGER_SOFT = "#241318"
DANGER_BORDER = "#5A212B"

def _pick_installed_font(candidates, fallback):
    if sys.platform != "win32":
        return fallback
    try:
        import winreg
        installed = set()
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts") as key:
                    i = 0
                    while True:
                        try:
                            name, _, _ = winreg.EnumValue(key, i)
                            installed.add(name.lower())
                            i += 1
                        except OSError:
                            break
            except OSError:
                continue
        for cand in candidates:
            needle = cand.lower()
            if any(needle in entry for entry in installed):
                return cand
    except Exception:
        pass
    return fallback


UI_FONT = _pick_installed_font(
    ("Noto Sans SC", "HarmonyOS Sans SC", "MiSans", "Segoe UI Variable Text", "Microsoft YaHei UI"),
    "Microsoft YaHei UI",
)
LATIN_FONT = _pick_installed_font(
    ("Segoe UI Variable Text", "Segoe UI"),
    "Segoe UI",
)
MONO_FONT = _pick_installed_font(
    ("Cascadia Mono", "Cascadia Code", "Consolas"),
    "Consolas",
)

FONT_BRAND = (LATIN_FONT, 11, "bold")
FONT_PAGE_TITLE = (UI_FONT, 15, "bold")
FONT_PAGE_SUB = (UI_FONT, 9)
FONT_SECTION = (UI_FONT, 10, "bold")
FONT_BODY = (UI_FONT, 9)
FONT_BODY_BOLD = (UI_FONT, 9, "bold")
FONT_SMALL = (UI_FONT, 8)
FONT_SMALL_BOLD = (UI_FONT, 8, "bold")
FONT_MONO = (MONO_FONT, 9)
FONT_MONO_SMALL = (MONO_FONT, 8)

_dpi_initialized = False


# ==================== DPI & Windows 11 Chrome ====================

def enable_dpi_awareness():
    """Enable per-monitor DPI awareness before creating Tk windows."""
    global _dpi_initialized
    if _dpi_initialized or sys.platform != "win32":
        return
    _dpi_initialized = True
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_scale(root: tk.Misc) -> float:
    """Return Windows DPI scale factor relative to 96 DPI."""
    try:
        dpi = root.winfo_fpixels("1i")
        return max(1.0, min(2.25, dpi / 96.0))
    except Exception:
        return 1.0


def px(value: int, scale: float) -> int:
    return max(1, int(round(value * scale)))


def _hex_to_colorref(hex_color: str) -> int:
    color = hex_color.lstrip("#")
    r = int(color[0:2], 16)
    g = int(color[2:4], 16)
    b = int(color[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_window_chrome(window: tk.Misc, caption_color: str = BG_APP,
                        border_color: str = BORDER_SUBTLE,
                        text_color: str = TEXT_PRIMARY):
    """Apply Windows 11 dark titlebar, caption color, and subtle border."""
    if sys.platform != "win32":
        return
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        dwm = ctypes.windll.dwmapi
        dark = ctypes.c_int(1)
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(dark), ctypes.sizeof(dark))
        for attr, color in (
            (35, caption_color),  # DWMWA_CAPTION_COLOR
            (34, border_color),   # DWMWA_BORDER_COLOR
            (36, text_color),     # DWMWA_TEXT_COLOR
        ):
            val = ctypes.c_int(_hex_to_colorref(color))
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:
        pass


def center_window(window: tk.Misc, width: int, height: int, scale: float = 1.0):
    w = px(width, scale)
    h = px(height, scale)
    sw = window.winfo_screenwidth()
    sh = window.winfo_screenheight()
    w = min(w, max(640, sw - 48))
    h = min(h, max(520, sh - 72))
    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 2 - 18)
    window.geometry(f"{w}x{h}+{x}+{y}")


def configure_ttk_styles(root: tk.Tk):
    """Configure crisp dark ttk styles so no light default widgets leak through."""
    style = ttk.Style(root)
    style.theme_use("clam")

    # Combobox dropdown popup colors
    root.option_add("*TCombobox*Listbox.background", BG_SURFACE)
    root.option_add("*TCombobox*Listbox.foreground", TEXT_PRIMARY)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT_SOFT)
    root.option_add("*TCombobox*Listbox.selectForeground", ACCENT)
    root.option_add("*TCombobox*Listbox.font", FONT_BODY)
    root.option_add("*TCombobox*Listbox.relief", "flat")
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

    style.configure(
        "Dark.TCombobox",
        fieldbackground=BG_INPUT,
        background=BG_SURFACE_ALT,
        foreground=TEXT_PRIMARY,
        arrowcolor=TEXT_SECONDARY,
        bordercolor=BORDER_SUBTLE,
        lightcolor=BG_INPUT,
        darkcolor=BG_INPUT,
        insertcolor=ACCENT,
        selectbackground=ACCENT_SOFT,
        selectforeground=TEXT_PRIMARY,
        padding=(10, 6),
        relief="flat",
        borderwidth=1,
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", BG_INPUT), ("disabled", BG_SURFACE)],
        foreground=[("readonly", TEXT_PRIMARY), ("disabled", TEXT_MUTED)],
        background=[("active", BG_HOVER), ("pressed", BG_HOVER)],
        bordercolor=[("focus", ACCENT), ("active", BORDER_STRONG)],
        arrowcolor=[("active", TEXT_PRIMARY), ("disabled", TEXT_MUTED)],
    )

    style.layout(
        "Dark.Vertical.TScrollbar",
        [
            (
                "Vertical.Scrollbar.trough",
                {
                    "children": [
                        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})
                    ],
                    "sticky": "ns",
                },
            )
        ],
    )
    style.configure(
        "Dark.Vertical.TScrollbar",
        troughcolor=BG_CONTENT,
        background=BORDER_STRONG,
        bordercolor=BG_CONTENT,
        lightcolor=BORDER_STRONG,
        darkcolor=BORDER_STRONG,
        gripcount=0,
        width=8,
        relief="flat",
        borderwidth=0,
    )
    style.map(
        "Dark.Vertical.TScrollbar",
        background=[("active", "#455B7E"), ("pressed", ACCENT_SOLID)],
    )


# ==================== Geometric Brand Mark ====================

class ShieldMark(tk.Canvas):
    """Minimal vector shield emblem matching app_icon.png."""

    def __init__(self, parent, size: int = 28, bg: str = BG_APP):
        super().__init__(parent, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0)
        s = size / 28.0
        # Rounded dark badge background
        self._rounded_rect(1 * s, 1 * s, 27 * s, 27 * s, 7 * s,
                           fill="#101A2D", outline="#2882B8", width=max(1, 1.3 * s))
        # Shield polygon
        pts = [
            14 * s, 5.2 * s,
            21.5 * s, 8.0 * s,
            20.6 * s, 16.5 * s,
            14 * s, 22.8 * s,
            7.4 * s, 16.5 * s,
            6.5 * s, 8.0 * s,
        ]
        self.create_polygon(pts, fill=ACCENT_SOLID, outline="#E0F2FE",
                            width=max(1, 1.1 * s), smooth=False)
        # Checkmark
        self.create_line(
            10.2 * s, 14.0 * s, 13.0 * s, 16.8 * s, 18.2 * s, 11.2 * s,
            fill="#FFFFFF", width=max(1.5, 2.1 * s),
            capstyle=tk.ROUND, joinstyle=tk.ROUND,
        )

    def _rounded_rect(self, x1, y1, x2, y2, r, **kwargs):
        points = [
            x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
            x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
            x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
        ]
        return self.create_polygon(points, smooth=True, **kwargs)


# ==================== Buttons ====================

_BUTTON_STYLES = {
    "primary": (ACCENT_SOLID, ACCENT_HOVER, "#FFFFFF", ACCENT_SOLID, "#0C4A6E", "#7DD3FC"),
    "secondary": (BG_SURFACE_ALT, BG_HOVER, TEXT_PRIMARY, BORDER_SUBTLE, BG_SURFACE, TEXT_MUTED),
    "ghost": (BG_APP, BG_SURFACE_ALT, TEXT_SECONDARY, BG_APP, BG_APP, TEXT_MUTED),
    "surface_ghost": (BG_SURFACE, BG_SURFACE_ALT, TEXT_SECONDARY, BG_SURFACE, BG_SURFACE, TEXT_MUTED),
    "accent_subtle": (ACCENT_SOFT, "#183952", ACCENT, ACCENT_BORDER, BG_SURFACE, TEXT_MUTED),
    "danger": (DANGER_SOLID, DANGER_HOVER, "#FFFFFF", DANGER_SOLID, "#451A1E", "#FCA5A5"),
    "danger_subtle": (DANGER_SOFT, "#351A22", DANGER, DANGER_BORDER, BG_SURFACE, TEXT_MUTED),
}


class FlatButton(tk.Frame):
    """Clean 1px-bordered flat button with hover state and consistent sizing."""

    def __init__(self, parent, text: str, command=None, variant: str = "secondary",
                 font=FONT_BODY, padx: int = 14, pady: int = 6,
                 fill_width: bool = False, anchor: str = "center"):
        self._variant = variant
        self._command = command
        self._enabled = True
        self._hover = False
        bg, _, fg, border, _, _ = _BUTTON_STYLES[variant]

        super().__init__(parent, bg=border, bd=0, highlightthickness=0)
        self.label = tk.Label(
            self, text=text, font=font, bg=bg, fg=fg,
            padx=padx, pady=pady, anchor=anchor, cursor="hand2",
        )
        self.label.pack(fill="both" if fill_width else "x", expand=True, padx=1, pady=1)

        for widget in (self, self.label):
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
            widget.bind("<Button-1>", self._on_click)

    def _apply_colors(self):
        bg, hover, fg, border, dis_bg, dis_fg = _BUTTON_STYLES[self._variant]
        if not self._enabled:
            self.configure(bg=BORDER_SUBTLE)
            self.label.configure(bg=dis_bg, fg=dis_fg, cursor="arrow")
        elif self._hover:
            self.configure(bg=hover if self._variant in ("primary", "danger") else BORDER_STRONG)
            self.label.configure(bg=hover, fg=fg, cursor="hand2")
        else:
            self.configure(bg=border)
            self.label.configure(bg=bg, fg=fg, cursor="hand2")

    def _on_enter(self, _=None):
        if self._enabled:
            self._hover = True
            self._apply_colors()

    def _on_leave(self, _=None):
        self._hover = False
        self._apply_colors()

    def _on_click(self, _=None):
        if self._enabled and self._command:
            self._command()

    def set_text(self, text: str):
        self.label.configure(text=text)

    def set_variant(self, variant: str):
        self._variant = variant
        self._apply_colors()

    def set_command(self, command):
        self._command = command

    def set_state(self, state: str):
        self._enabled = (state != "disabled")
        if not self._enabled:
            self._hover = False
        self._apply_colors()

    def config(self, **kwargs):
        if "text" in kwargs:
            self.set_text(kwargs.pop("text"))
        if "variant" in kwargs:
            self.set_variant(kwargs.pop("variant"))
        if "command" in kwargs:
            self.set_command(kwargs.pop("command"))
        if "state" in kwargs:
            self.set_state(kwargs.pop("state"))
        if kwargs:
            super().config(**kwargs)

    configure = config


# ==================== Toggle Switch ====================

class ToggleSwitch(tk.Canvas):
    """Minimal vector pill toggle switch bound to a BooleanVar/IntVar."""

    def __init__(self, parent, variable, command=None, scale: float = 1.0, bg: str = BG_SURFACE):
        self._track_w = px(38, scale)
        self._track_h = px(20, scale)
        super().__init__(parent, width=self._track_w, height=self._track_h, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.variable = variable
        self._command = command
        self._scale = scale
        self._trace_id = self.variable.trace_add("write", lambda *_: self._draw())
        self.bind("<Button-1>", self._toggle)
        self.bind("<Destroy>", self._on_destroy)
        self._draw()

    def _on_destroy(self, _=None):
        try:
            self.variable.trace_remove("write", self._trace_id)
        except Exception:
            pass

    def _toggle(self, _=None):
        self.variable.set(0 if bool(self.variable.get()) else 1)
        if self._command:
            self._command()

    def _draw(self):
        self.delete("all")
        on = bool(self.variable.get())
        w, h = self._track_w, self._track_h
        r = h / 2.0
        track_fill = ACCENT_SOLID if on else "#263348"
        track_outline = ACCENT_SOLID if on else BORDER_STRONG

        # Pill track
        self.create_oval(1, 1, h - 1, h - 1, fill=track_fill, outline=track_outline, width=1)
        self.create_oval(w - h + 1, 1, w - 1, h - 1, fill=track_fill, outline=track_outline, width=1)
        self.create_rectangle(r, 1, w - r, h - 1, fill=track_fill, outline=track_fill)
        self.create_line(r, 1, w - r, 1, fill=track_outline, width=1)
        self.create_line(r, h - 1, w - r, h - 1, fill=track_outline, width=1)

        # Thumb knob
        pad = max(2, int(round(3 * self._scale)))
        knob = h - pad * 2
        kx = (w - pad - knob) if on else pad
        knob_color = "#FFFFFF" if on else "#CBD5E1"
        self.create_oval(kx, pad, kx + knob, pad + knob, fill=knob_color, outline="")


# ==================== Inputs ====================

class StyledEntry(tk.Frame):
    """Dark recessed input with crisp 1px focus highlight border."""

    def __init__(self, parent, textvariable=None, show: str = "",
                 mono: bool = False, readonly: bool = False, width: int = 0):
        super().__init__(parent, bg=BORDER_SUBTLE, bd=0, highlightthickness=0)
        inner = tk.Frame(self, bg=BG_INPUT)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        kwargs = {
            "bg": BG_INPUT,
            "fg": TEXT_PRIMARY,
            "insertbackground": ACCENT,
            "selectbackground": ACCENT_SOFT,
            "selectforeground": TEXT_PRIMARY,
            "disabledbackground": BG_SURFACE,
            "disabledforeground": TEXT_MUTED,
            "readonlybackground": BG_INPUT,
            "relief": "flat",
            "bd": 0,
            "font": FONT_MONO if mono else FONT_BODY,
        }
        if textvariable is not None:
            kwargs["textvariable"] = textvariable
        if show:
            kwargs["show"] = show
        if width:
            kwargs["width"] = width

        self.entry = tk.Entry(inner, **kwargs)
        self.entry.pack(fill="both", expand=True, padx=10, pady=6)

        if readonly:
            self.entry.configure(state="readonly", fg=TEXT_SECONDARY)

        self.entry.bind("<FocusIn>", lambda _: self.configure(bg=ACCENT))
        self.entry.bind("<FocusOut>", lambda _: self.configure(bg=BORDER_SUBTLE))

    def get(self) -> str:
        return self.entry.get()

    def set(self, value: str):
        prev = self.entry.cget("state")
        if prev == "readonly":
            self.entry.configure(state="normal")
        self.entry.delete(0, tk.END)
        self.entry.insert(0, value)
        if prev == "readonly":
            self.entry.configure(state="readonly")

    def delete(self, first, last=None):
        self.entry.delete(first, last)

    def insert(self, index, value):
        self.entry.insert(index, value)

    def focus_set(self):
        self.entry.focus_set()

    def set_show(self, char: str):
        self.entry.configure(show=char)


class SegmentedControl(tk.Frame):
    """Minimal segmented control for mutually exclusive choices."""

    def __init__(self, parent, options, variable: tk.StringVar, command=None):
        super().__init__(parent, bg=BORDER_SUBTLE, bd=0, highlightthickness=0)
        self._inner = tk.Frame(self, bg=BG_INPUT, padx=3, pady=3)
        self._inner.pack(fill="both", expand=True, padx=1, pady=1)
        self.variable = variable
        self._command = command
        self._items = {}
        self._enabled = True
        self._signature = None

        self._trace_id = self.variable.trace_add("write", lambda *_: self._refresh())
        self.bind("<Destroy>", self._on_destroy)
        self.set_options(options)

    def set_options(self, options, enabled: bool = True, empty_text: str = "N/A"):
        """Rebuild segment buttons dynamically (no-op when options are unchanged)."""
        opts_tuple = tuple((str(v), str(c)) for v, c in (options or ()))
        next_sig = (opts_tuple, bool(enabled and opts_tuple), str(empty_text))
        if next_sig == self._signature:
            self._refresh()
            return
        self._signature = next_sig

        for child in self._inner.winfo_children():
            child.destroy()
        self._items = {}
        self._enabled = bool(enabled and opts_tuple)

        if not opts_tuple:
            lbl = tk.Label(
                self._inner, text=empty_text, font=FONT_SMALL,
                fg=TEXT_MUTED, bg=BG_INPUT, padx=10, pady=5, anchor="center",
            )
            lbl.pack(side="left", fill="x", expand=True)
            return

        pad_x = 8 if len(opts_tuple) >= 5 else 12
        for idx, (value, caption) in enumerate(opts_tuple):
            lbl = tk.Label(
                self._inner, text=caption, font=FONT_BODY_BOLD,
                padx=pad_x, pady=5, cursor="hand2" if self._enabled else "arrow", anchor="center",
            )
            lbl.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 3, 0))
            if self._enabled:
                lbl.bind("<Button-1>", lambda _e, v=value: self._select(v))
            self._items[value] = lbl
        self._refresh()

    def _on_destroy(self, _=None):
        try:
            self.variable.trace_remove("write", self._trace_id)
        except Exception:
            pass

    def _select(self, value: str):
        if not self._enabled:
            return
        if self.variable.get() != value:
            self.variable.set(value)
        if self._command:
            self._command()

    def _refresh(self):
        current = self.variable.get()
        for value, lbl in self._items.items():
            if not self._enabled:
                lbl.configure(bg=BG_INPUT, fg=TEXT_MUTED)
            elif value == current:
                lbl.configure(bg=ACCENT_SOFT, fg=ACCENT)
            else:
                lbl.configure(bg=BG_INPUT, fg=TEXT_SECONDARY)


# ==================== Layout Containers ====================

class Card(tk.Frame):
    """Elevated Obsidian surface container with 1px hairline border."""

    def __init__(self, parent, title: str = None, subtitle: str = None,
                 danger: bool = False, pad: int = 18):
        border = DANGER_BORDER if danger else BORDER_SUBTLE
        bg = DANGER_SOFT if danger else BG_SURFACE
        super().__init__(parent, bg=border, bd=0, highlightthickness=0)
        self.bg_color = bg
        self.body = tk.Frame(self, bg=bg, padx=pad, pady=pad)
        self.body.pack(fill="both", expand=True, padx=1, pady=1)
        self.header = None

        if title:
            self.header = tk.Frame(self.body, bg=bg)
            self.header.pack(fill="x", pady=(0, 12))
            left = tk.Frame(self.header, bg=bg)
            left.pack(side="left", fill="x", expand=True)
            tk.Label(
                left, text=title, font=FONT_SECTION,
                fg=DANGER if danger else TEXT_PRIMARY, bg=bg, anchor="w",
            ).pack(anchor="w")
            if subtitle:
                tk.Label(
                    left, text=subtitle, font=FONT_SMALL,
                    fg="#FCA5A5" if danger else TEXT_SECONDARY, bg=bg, anchor="w",
                ).pack(anchor="w", pady=(2, 0))


class SettingRow(tk.Frame):
    """Horizontal setting row with title, description, and right-aligned control."""

    def __init__(self, parent, title: str, description: str = "",
                 bg: str = BG_SURFACE, divider: bool = False):
        super().__init__(parent, bg=bg)
        if divider:
            tk.Frame(self, bg=BORDER_SUBTLE, height=1).pack(fill="x", pady=(0, 12))
        row = tk.Frame(self, bg=bg)
        row.pack(fill="x")
        self.left = tk.Frame(row, bg=bg)
        self.left.pack(side="left", fill="x", expand=True, padx=(0, 16))
        self.title_label = tk.Label(
            self.left, text=title, font=FONT_BODY_BOLD, fg=TEXT_PRIMARY, bg=bg, anchor="w"
        )
        self.title_label.pack(anchor="w")
        self.desc_label = None
        if description:
            self.desc_label = tk.Label(
                self.left, text=description, font=FONT_SMALL, fg=TEXT_SECONDARY,
                bg=bg, anchor="w", justify="left",
            )
            self.desc_label.pack(anchor="w", pady=(2, 0))
        self.right = tk.Frame(row, bg=bg)
        self.right.pack(side="right")


class ScrollablePage(tk.Frame):
    """Smooth vertical scrollable workspace page with auto-hiding dark scrollbar."""

    def __init__(self, parent, bg: str = BG_CONTENT):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.scrollbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self._on_scroll)

        self.canvas.pack(side="left", fill="both", expand=True)
        self._scrollbar_visible = False

        self.inner.bind("<Configure>", self._sync_scrollregion)
        self.canvas.bind("<Configure>", self._sync_width)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_scroll(self, first, last):
        self.scrollbar.set(first, last)
        needs_bar = not (float(first) <= 0.0 and float(last) >= 1.0)
        if needs_bar and not self._scrollbar_visible:
            self.scrollbar.pack(side="right", fill="y", padx=(0, 4), pady=8)
            self._scrollbar_visible = True
        elif not needs_bar and self._scrollbar_visible:
            self.scrollbar.pack_forget()
            self._scrollbar_visible = False

    def _sync_scrollregion(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _sync_width(self, event):
        self.canvas.itemconfigure(self._window_id, width=event.width)

    def _bind_wheel(self, _=None):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_wheel(self, _=None):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, event):
        # Don't hijack scrolling when pointer is over a Text or Listbox widget
        widget = event.widget
        if isinstance(widget, (tk.Text, tk.Listbox)):
            return
        if self._scrollbar_visible:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


class EditableList(tk.Frame):
    """Unified dark list box with border, slim scrollbar, and add/remove controls."""

    def __init__(self, parent, title: str, items, on_add, subtitle: str = "",
                 mono: bool = False, height: int = 4, bg: str = BG_SURFACE):
        super().__init__(parent, bg=bg)
        header = tk.Frame(self, bg=bg)
        header.pack(fill="x", pady=(0, 6))

        left = tk.Frame(header, bg=bg)
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=FONT_BODY_BOLD, fg=TEXT_PRIMARY, bg=bg).pack(side="left")
        self.count_label = tk.Label(left, text="", font=FONT_SMALL, fg=TEXT_MUTED, bg=bg)
        self.count_label.pack(side="left", padx=(8, 0))
        if subtitle:
            tk.Label(self, text=subtitle, font=FONT_SMALL, fg=TEXT_SECONDARY, bg=bg).pack(
                anchor="w", pady=(0, 6)
            )

        actions = tk.Frame(header, bg=bg)
        actions.pack(side="right")
        FlatButton(actions, "移除", self.remove_selected, variant="surface_ghost",
                   font=FONT_SMALL, padx=10, pady=3).pack(side="right", padx=(6, 0))
        FlatButton(actions, "+ 添加", on_add, variant="accent_subtle",
                   font=FONT_SMALL_BOLD, padx=10, pady=3).pack(side="right")

        box_border = tk.Frame(self, bg=BORDER_SUBTLE)
        box_border.pack(fill="both", expand=True)
        box_inner = tk.Frame(box_border, bg=BG_INPUT)
        box_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.listbox = tk.Listbox(
            box_inner,
            bg=BG_INPUT,
            fg=TEXT_PRIMARY,
            selectbackground=ACCENT_SOFT,
            selectforeground=ACCENT,
            font=FONT_MONO_SMALL if mono else FONT_BODY,
            height=height,
            relief="flat",
            bd=0,
            highlightthickness=0,
            activestyle="none",
            exportselection=False,
        )
        sb = ttk.Scrollbar(box_inner, orient="vertical", command=self.listbox.yview,
                           style="Dark.Vertical.TScrollbar")
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=4)
        sb.pack(side="right", fill="y", padx=2, pady=2)
        self.listbox.bind("<Delete>", lambda _: self.remove_selected())

        for item in items:
            self.listbox.insert(tk.END, item)
        self._update_count()

    def add_item(self, value: str):
        value = value.strip()
        if not value:
            return
        existing = self.get_items()
        if value not in existing:
            self.listbox.insert(tk.END, value)
            self._update_count()

    def remove_selected(self):
        sel = self.listbox.curselection()
        if sel:
            self.listbox.delete(sel[0])
            self._update_count()

    def get_items(self):
        return [self.listbox.get(i) for i in range(self.listbox.size())]

    def _update_count(self):
        n = self.listbox.size()
        self.count_label.configure(text=f"{n} 项" if n else "未添加")


# ==================== Inline Status Banner ====================

class ToastBanner(tk.Frame):
    """Non-blocking inline status pill for save feedback and live hints."""

    def __init__(self, parent, bg: str = BG_APP):
        super().__init__(parent, bg=bg)
        self._timer = None
        self.dot = tk.Label(self, text="", font=(LATIN_FONT, 9), fg=SUCCESS, bg=bg)
        self.dot.pack(side="left", padx=(0, 6))
        self.label = tk.Label(self, text="", font=FONT_SMALL, fg=TEXT_SECONDARY, bg=bg)
        self.label.pack(side="left")

    def show(self, message: str, tone: str = "info", duration_ms: int = 4000):
        if self._timer is not None:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
            self._timer = None
        colors = {
            "success": SUCCESS,
            "info": ACCENT,
            "warning": WARNING,
            "error": DANGER,
            "muted": TEXT_MUTED,
        }
        color = colors.get(tone, ACCENT)
        self.dot.configure(text="●" if message else "", fg=color)
        self.label.configure(text=message, fg=TEXT_PRIMARY if tone in ("success", "error") else TEXT_SECONDARY)
        if duration_ms and message:
            self._timer = self.after(duration_ms, self.clear)

    def clear(self):
        self._timer = None
        self.dot.configure(text="")
        self.label.configure(text="")


# ==================== Dark Input Dialog ====================

def ask_dark_string(parent, title: str, prompt: str, initial: str = "",
                    mono: bool = False):
    """Clean Obsidian-themed replacement for tkinter.simpledialog.askstring."""
    result = {"value": None}
    scale = get_scale(parent)

    dlg = tk.Toplevel(parent)
    dlg.withdraw()
    dlg.title(title)
    dlg.configure(bg=BG_CONTENT)
    dlg.resizable(False, False)
    dlg.transient(parent)
    dlg.grab_set()

    wrap = tk.Frame(dlg, bg=BG_CONTENT, padx=22, pady=18)
    wrap.pack(fill="both", expand=True)

    tk.Label(wrap, text=title, font=FONT_SECTION, fg=TEXT_PRIMARY, bg=BG_CONTENT).pack(anchor="w")
    tk.Label(wrap, text=prompt, font=FONT_SMALL, fg=TEXT_SECONDARY, bg=BG_CONTENT,
             wraplength=px(380, scale), justify="left").pack(anchor="w", pady=(4, 12))

    entry = StyledEntry(wrap, mono=mono)
    entry.pack(fill="x", pady=(0, 16))
    if initial:
        entry.set(initial)

    actions = tk.Frame(wrap, bg=BG_CONTENT)
    actions.pack(fill="x")

    def confirm(_=None):
        val = entry.get().strip()
        result["value"] = val if val else None
        dlg.destroy()

    def cancel(_=None):
        dlg.destroy()

    FlatButton(actions, "确定", confirm, variant="primary",
               font=FONT_BODY_BOLD, padx=16, pady=5).pack(side="right", padx=(8, 0))
    FlatButton(actions, "取消", cancel, variant="secondary",
               font=FONT_BODY, padx=14, pady=5).pack(side="right")

    dlg.bind("<Return>", confirm)
    dlg.bind("<Escape>", cancel)

    w = px(440, scale)
    h = px(185, scale)
    dlg.update_idletasks()
    px_x = parent.winfo_rootx() + max(0, (parent.winfo_width() - w) // 2)
    px_y = parent.winfo_rooty() + max(0, (parent.winfo_height() - h) // 2)
    dlg.geometry(f"{w}x{h}+{px_x}+{px_y}")
    apply_window_chrome(dlg, caption_color=BG_CONTENT)
    dlg.deiconify()
    entry.focus_set()
    dlg.wait_window()
    return result["value"]
