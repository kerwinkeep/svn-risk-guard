"""Carbon & Emerald Aegis Studio audit progress floating HUD."""
import io
import os
import subprocess
import sys
import threading
import time

CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


class AuditProgressWindow:
    """Isolated subprocess progress window with UTF-8 pipe updates."""

    def __init__(self, repo_name: str, mode_name: str = "最新改动审查"):
        self.repo_name = repo_name
        self.mode_name = mode_name
        self.proc = None

    def start(self):
        script_path = os.path.abspath(__file__)
        python_exe = sys.executable
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        try:
            self.proc = subprocess.Popen(
                [python_exe, "-X", "utf8", script_path, "--ui", self.repo_name, self.mode_name],
                stdin=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
                creationflags=CREATE_NO_WINDOW,
            )
        except Exception as e:
            print(f"Failed to launch progress window process: {e}", file=sys.stderr)

    def update_progress(self, percent: int, step_msg: str):
        if self.proc and self.proc.poll() is None and self.proc.stdin:
            try:
                self.proc.stdin.write(f"{percent}|{step_msg}\n")
                self.proc.stdin.flush()
            except Exception:
                pass

    def close(self):
        if self.proc and self.proc.poll() is None and self.proc.stdin:
            try:
                self.proc.stdin.write("100|CLOSE\n")
                self.proc.stdin.flush()
                self.proc.stdin.close()
            except Exception:
                pass


def _run_ui_process(repo_name: str, mode_name: str):
    import ctypes
    import tkinter as tk

    base_dir = os.path.dirname(os.path.abspath(__file__))
    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)

    import system_manager
    import ui_theme as ui

    ui.enable_dpi_awareness()
    system_manager.set_taskbar_identity()

    BG = "#101218"
    SURFACE = "#161A23"
    BORDER = "#282F3D"
    TRACK = "#0D1016"
    TEXT1 = "#F3F5F8"
    TEXT2 = "#9AA4B5"
    EMERALD = "#10B981"
    EMERALD_LT = "#34D399"

    root = tk.Tk()
    root.withdraw()
    system_manager.set_window_icon(root)
    scale = ui.get_scale(root)

    root.title("SVN Risk Guard · 审计进度")
    root.attributes("-topmost", True)
    root.resizable(False, False)
    root.configure(bg=BG)

    w = ui.px(440, scale)
    h = ui.px(164, scale)
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x_pos = max(16, sw - w - ui.px(24, scale))
    y_pos = max(16, sh - h - ui.px(64, scale))
    root.geometry(f"{w}x{h}+{x_pos}+{y_pos}")

    wrap = tk.Frame(root, bg=BG, padx=16, pady=14)
    wrap.pack(fill="both", expand=True)

    outer = tk.Frame(wrap, bg=BORDER)
    outer.pack(fill="both", expand=True)
    card = tk.Frame(outer, bg=SURFACE, padx=15, pady=14)
    card.pack(fill="both", expand=True, padx=1, pady=1)

    top = tk.Frame(card, bg=SURFACE)
    top.pack(fill="x")

    # Render crisp app_icon.png if Pillow is present, else emerald shield dot
    icon_label = None
    png_path = os.path.join(base_dir, "app_icon.png")
    if os.path.isfile(png_path):
        try:
            from PIL import Image, ImageTk
            sz = ui.px(28, scale)
            im = Image.open(png_path).resize((sz, sz), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(im)
            icon_label = tk.Label(top, image=photo, bg=SURFACE, bd=0)
            icon_label._photo = photo
            icon_label.pack(side="left", padx=(0, 10))
        except Exception:
            pass

    title_col = tk.Frame(top, bg=SURFACE)
    title_col.pack(side="left", fill="x", expand=True)

    tk.Label(
        title_col, text=repo_name, font=("Microsoft YaHei UI", 10, "bold"),
        fg=TEXT1, bg=SURFACE, anchor="w",
    ).pack(anchor="w")
    tk.Label(
        title_col, text=mode_name, font=("Microsoft YaHei UI", 8),
        fg=EMERALD_LT, bg=SURFACE, anchor="w",
    ).pack(anchor="w")

    percent_label = tk.Label(
        top, text="0%", font=("Consolas", 12, "bold"),
        fg=EMERALD_LT, bg=SURFACE,
    )
    percent_label.pack(side="right", anchor="n")

    step_label = tk.Label(
        card, text="正在初始化扫描环境…", font=("Microsoft YaHei UI", 8.5),
        fg=TEXT2, bg=SURFACE, anchor="w",
    )
    step_label.pack(fill="x", pady=(14, 9))

    bar_h = ui.px(8, scale)
    bar_canvas = tk.Canvas(card, height=bar_h, bg=SURFACE, highlightthickness=0, bd=0)
    bar_canvas.pack(fill="x")

    state = {"current": 0, "target": 0, "running": True}

    def draw_bar(pct: int):
        bar_canvas.delete("all")
        cw = max(10, bar_canvas.winfo_width())
        r = bar_h / 2.0
        bar_canvas.create_oval(0, 0, bar_h, bar_h, fill=TRACK, outline="")
        bar_canvas.create_oval(cw - bar_h, 0, cw, bar_h, fill=TRACK, outline="")
        bar_canvas.create_rectangle(r, 0, cw - r, bar_h, fill=TRACK, outline="")
        if pct > 0:
            fw = max(bar_h, int(round(cw * (pct / 100.0))))
            fill_col = EMERALD_LT if pct >= 100 else EMERALD
            bar_canvas.create_oval(0, 0, bar_h, bar_h, fill=fill_col, outline="")
            bar_canvas.create_oval(fw - bar_h, 0, fw, bar_h, fill=fill_col, outline="")
            if fw > bar_h:
                bar_canvas.create_rectangle(r, 0, fw - r, bar_h, fill=fill_col, outline="")

    bar_canvas.bind("<Configure>", lambda _: draw_bar(state["current"]))

    def _anim_loop():
        if not state["running"]:
            return
        if state["current"] < state["target"]:
            step = max(1, (state["target"] - state["current"]) // 4)
            state["current"] = min(state["target"], state["current"] + step)
            percent_label.configure(text=f"{state['current']}%")
            draw_bar(state["current"])
        root.after(28, _anim_loop)

    def _stdin_reader():
        stream = (
            io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
            if hasattr(sys.stdin, "buffer") else sys.stdin
        )
        for line in stream:
            line = line.strip()
            if not line:
                continue
            if line == "100|CLOSE":
                state["target"] = 100
                time.sleep(0.55)
                state["running"] = False
                root.after(0, root.destroy)
                break
            parts = line.split("|", 1)
            try:
                pct = int(parts[0])
                msg = parts[1] if len(parts) > 1 else ""
                state["target"] = min(100, max(0, pct))
                if msg:
                    root.after(0, lambda m=msg: step_label.configure(text=m))
            except Exception:
                pass

    threading.Thread(target=_stdin_reader, daemon=True).start()
    root.update_idletasks()
    ui.apply_window_chrome(root, caption_color=BG, border_color=BORDER)
    try:
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        pref = ctypes.c_int(2)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), ctypes.sizeof(pref))
    except Exception:
        pass
    draw_bar(0)
    root.deiconify()
    _anim_loop()
    root.mainloop()


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--ui":
        _run_ui_process(sys.argv[2], sys.argv[3])
