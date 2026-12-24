"""SVN Risk Guard Installer Wizard — unified Obsidian Slate UI."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import model_catalog
import system_manager
import ui_theme as ui
from app_version import VERSION

CONFIG_PATH = Path(BASE_DIR) / "config.json"


def load_current_config():
    try:
        with Path(CONFIG_PATH).open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError:
        pass
    else:
        if not isinstance(config, dict):
            raise ValueError("Invalid config.json")
        return config
    return {
        "svn": {
            "scan_root_dirs": [],
            "explicit_working_copy_paths": [],
            "exclude_patterns": [
                "*.idea*",
                "*build*",
                "*.gradle*",
                "*.git*",
                "*node_modules*",
            ],
            "scan_max_depth": 3,
            "poll_interval_seconds": 10,
            "svn_binary": "svn",
        },
        "rules": {
            "notify_on_all_changes": True,
            "sensitive_path_patterns": [
                r".*ad.*",
                r".*billing.*",
                r".*pay.*",
                r".*splash.*",
                r".*main.*",
                r".*gradle.*",
                r".*AndroidManifest\.xml",
            ],
        },
        "llm_evaluator": {
            "enabled": True,
            "provider": "deepseek",
            "model": "deepseek-flash",
            "api_key": "",
            "api_base": "https://api.deepseek.com",
            "thinking_level": "high",
            "temperature": 0.1,
            "full_context_audit": True,
            "request_timeout": 120,
        },
        "notifications": {
            "toast_enabled": True,
            "play_sound": True,
            "auto_open_report_browser": True,
            "only_high_risk": False,
        },
        "reports": {
            "output_dir": "reports",
        },
    }


def configure_install(api_key, model, thinking_level, scan_dir, poll_interval, options):
    if not scan_dir or not Path(scan_dir).is_dir():
        raise ValueError("请选择存在的 SVN 工作副本目录或其上级目录。")
    cfg = load_current_config()
    llm = cfg.setdefault("llm_evaluator", {})
    llm.update(enabled=bool(api_key), api_key=api_key, model=model, thinking_level=thinking_level.lower())
    svn = cfg.setdefault("svn", {})
    svn.update(scan_root_dirs=[scan_dir], poll_interval_seconds=max(3, int(poll_interval)))

    path = Path(CONFIG_PATH)
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", newline="\r\n", delete=False
    ) as file:
        pending = Path(file.name)
        try:
            json.dump(cfg, file, indent=2, ensure_ascii=False)
            file.write("\n")
            file.close()
            pending.replace(path)
        finally:
            file.close()
            pending.unlink(missing_ok=True)

    steps = [
        ("开机自启设置", system_manager.enable_autostart if options.get("autostart", True)
         else system_manager.disable_autostart),
    ]
    if options.get("desktop", True):
        steps.append(("桌面快捷方式", system_manager.create_desktop_shortcut))
    if options.get("startmenu", True):
        steps.extend([
            ("开始菜单快捷方式", system_manager.create_start_menu_shortcut),
            ("通知和报告链接注册", system_manager.register_aumid),
        ])
    if options.get("hook", True):
        steps.append(("TortoiseSVN Hook", system_manager.install_tortoisesvn_hook))
    steps.append(("后台启动", system_manager.start_service))
    return [label for label, action in steps if not action()]


def save_and_install(api_key, model, thinking_level, scan_dir, poll_interval, options, parent_window):
    if not scan_dir or not Path(scan_dir).is_dir():
        messagebox.showwarning("检查监控目录", "请选择存在的 SVN 工作副本或其上级目录。", parent=parent_window)
        return
    if not model:
        messagebox.showwarning("检查模型", "请填写或选择模型名称。", parent=parent_window)
        return
    try:
        failures = configure_install(api_key, model, thinking_level, scan_dir, poll_interval, options)
    except (OSError, ValueError, TypeError, AttributeError):
        messagebox.showerror(
            "配置失败",
            "请检查安装目录写入权限和 config.json 格式，然后运行安装自检.bat。",
            parent=parent_window,
        )
        return
    status = (
        "以下操作需要检查：" + "、".join(failures)
        if failures else "已保存配置并启动后台守护服务。"
    )
    ai_status = "AI 审计已启用。" if api_key else "当前为离线模式，之后可在控制中心填入 API Key。"
    prompt = f"{status}\n{ai_status}\n\n现在运行安装自检并查看报告？"
    if messagebox.askyesno("SVN Risk Guard 安装完成", prompt, parent=parent_window):
        subprocess.Popen(
            [
                os.path.join(os.path.dirname(sys.executable), "python.exe"),
                "-B", "-X", "utf8",
                os.path.join(BASE_DIR, "diagnostics.py"),
                "--open-report",
            ],
            cwd=BASE_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
    parent_window.destroy()


def run_gui():
    exe_path = os.path.join(BASE_DIR, "SVN Risk Guard.exe")
    wv_loader = os.path.join(BASE_DIR, "webview2", "WebView2Loader.dll")
    if "--tk" not in sys.argv and os.path.isfile(exe_path) and os.path.isfile(wv_loader):
        subprocess.Popen([exe_path, "--wizard"], cwd=BASE_DIR)
        return
    ui.enable_dpi_awareness()
    system_manager.set_taskbar_identity()
    root = tk.Tk()
    root.withdraw()

    try:
        cur_cfg = load_current_config()
    except (OSError, ValueError):
        messagebox.showerror("读取配置失败", "请备份并检查 config.json，然后运行安装自检.bat。", parent=root)
        root.destroy()
        return

    cur_llm = cur_cfg.get("llm_evaluator", {})
    cur_svn = cur_cfg.get("svn", {})

    scale = ui.get_scale(root)
    ui.configure_ttk_styles(root)
    system_manager.set_window_icon(root)

    root.title(f"SVN Risk Guard {VERSION} · 安装向导")
    root.resizable(False, False)
    root.configure(bg=ui.BG_CONTENT)
    ui.center_window(root, 600, 590, scale)

    # Top brand header
    hdr = tk.Frame(root, bg=ui.BG_APP, padx=26, pady=18)
    hdr.pack(fill="x")
    ui.ShieldMark(hdr, size=ui.px(32, scale), bg=ui.BG_APP).pack(side="left", padx=(0, 12))
    hdr_text = tk.Frame(hdr, bg=ui.BG_APP)
    hdr_text.pack(side="left", fill="x", expand=True)
    tk.Label(hdr_text, text=f"SVN Risk Guard  v{VERSION}", font=ui.FONT_PAGE_TITLE,
             fg=ui.TEXT_PRIMARY, bg=ui.BG_APP, anchor="w").pack(anchor="w")
    tk.Label(hdr_text, text="快速配置本地 SVN 监控目录、AI 审计凭证与系统集成",
             font=ui.FONT_SMALL, fg=ui.TEXT_SECONDARY, bg=ui.BG_APP, anchor="w").pack(anchor="w", pady=(2, 0))

    tk.Frame(root, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x")

    # Main form area
    body = tk.Frame(root, bg=ui.BG_CONTENT, padx=24, pady=18)
    body.pack(fill="both", expand=True)

    # Card 1: AI & Repository
    c_main = ui.Card(body, pad=16)
    c_main.pack(fill="x", pady=(0, 14))

    tk.Label(c_main.body, text="API Key（DeepSeek / OpenAI 兼容，可留空稍后配置）",
             font=ui.FONT_BODY_BOLD, fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
    api_key_entry = ui.StyledEntry(c_main.body, show="*", mono=True)
    api_key_entry.pack(fill="x", pady=(0, 12))
    api_key_entry.set(cur_llm.get("api_key", ""))

    api_base = cur_llm.get("api_base", "https://api.deepseek.com")
    init_catalog, init_fresh = model_catalog.load_cached_catalog(api_base, cur_llm.get("model", "deepseek-flash"))
    catalog_state = {
        "catalog": init_catalog,
        "efforts": [],
        "fetching": False,
    }

    row_ai = tk.Frame(c_main.body, bg=ui.BG_SURFACE)
    row_ai.pack(fill="x", pady=(0, 12))
    row_ai.columnconfigure(0, weight=1)
    row_ai.columnconfigure(1, weight=1)

    tk.Label(row_ai, text="审计模型", font=ui.FONT_BODY_BOLD,
             fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=(0, 5))
    tk.Label(row_ai, text="思考强度（Reasoning Effort）", font=ui.FONT_BODY_BOLD,
             fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=0, column=1, sticky="w", pady=(0, 5))

    model_cell = tk.Frame(row_ai, bg=ui.BG_SURFACE)
    model_cell.grid(row=1, column=0, sticky="ew", padx=(0, 10))
    model_combo = ttk.Combobox(
        model_cell,
        values=catalog_state["catalog"].model_ids(),
        font=ui.FONT_BODY,
        style="Dark.TCombobox",
    )
    model_combo.pack(side="left", fill="x", expand=True, padx=(0, 6))
    model_combo.set(cur_llm.get("model", "deepseek-flash"))

    cur_th = (cur_llm.get("thinking_level") or "high").strip().lower()
    th_var = tk.StringVar(value=cur_th)
    seg_th = ui.SegmentedControl(row_ai, [], th_var)
    seg_th.grid(row=1, column=1, sticky="ew")

    def _sync_efforts(_=None):
        mid = model_combo.get().strip() or "deepseek-flash"
        levels, default_effort, _src, _temp = model_catalog.get_model_effort_info(
            catalog_state["catalog"], mid, api_base
        )
        catalog_state["efforts"] = list(levels)
        if levels:
            th_var.set(model_catalog.pick_best_effort(th_var.get(), levels, default_effort))
            seg_th.set_options([(lvl, lvl) for lvl in levels], enabled=True)
        else:
            th_var.set("")
            seg_th.set_options([], enabled=False, empty_text="not supported")

    def _refresh_wizard_models():
        if catalog_state["fetching"]:
            return
        catalog_state["fetching"] = True
        btn_refresh.set_state("disabled")
        key_val = api_key_entry.get().strip()
        cur_m = model_combo.get().strip()

        def _worker():
            res = model_catalog.resolve_catalog(api_base, key_val, cur_m, allow_public_catalog=True, timeout=10)

            def _apply():
                catalog_state["fetching"] = False
                btn_refresh.set_state("normal")
                catalog_state["catalog"] = res
                ids = res.model_ids()
                sel = model_combo.get().strip()
                vals = [sel] + ids if sel and sel not in ids else ids
                if vals:
                    model_combo.configure(values=vals)
                _sync_efforts()

            try:
                root.after(0, _apply)
            except Exception:
                catalog_state["fetching"] = False

        threading.Thread(target=_worker, daemon=True).start()

    btn_refresh = ui.FlatButton(
        model_cell, "刷新", command=_refresh_wizard_models,
        variant="secondary", font=ui.FONT_SMALL, padx=8, pady=5,
    )
    btn_refresh.pack(side="left")

    model_combo.bind("<<ComboboxSelected>>", _sync_efforts)
    model_combo.bind("<FocusOut>", _sync_efforts)
    model_combo.bind("<MouseWheel>", lambda _e: "break")
    _sync_efforts()
    if cur_llm.get("api_key") and not init_fresh:
        root.after(150, _refresh_wizard_models)

    tk.Label(c_main.body, text="SVN 项目代码根目录", font=ui.FONT_BODY_BOLD,
             fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
    dir_row = tk.Frame(c_main.body, bg=ui.BG_SURFACE)
    dir_row.pack(fill="x")

    default_dir = next(iter(cur_svn.get("scan_root_dirs", [])), "")
    scan_dir_entry = ui.StyledEntry(dir_row, mono=True)
    scan_dir_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
    scan_dir_entry.set(default_dir)

    def _browse_dir():
        d = filedialog.askdirectory(title="选择代码监控根目录", initialdir=scan_dir_entry.get(), parent=root)
        if d:
            scan_dir_entry.set(d.replace("/", "\\"))

    ui.FlatButton(dir_row, "浏览", command=_browse_dir, variant="secondary",
                  font=ui.FONT_SMALL, padx=12, pady=6).pack(side="right")

    # Card 2: System Integration toggles
    c_sys = ui.Card(body, title="系统集成选项", pad=16)
    c_sys.pack(fill="x")

    var_autostart = tk.BooleanVar(value=True)
    var_desktop = tk.BooleanVar(value=True)
    var_startmenu = tk.BooleanVar(value=True)
    var_hook = tk.BooleanVar(value=True)

    grid_sys = tk.Frame(c_sys.body, bg=ui.BG_SURFACE)
    grid_sys.pack(fill="x")
    grid_sys.columnconfigure(0, weight=1)
    grid_sys.columnconfigure(1, weight=1)

    opts_meta = (
        (0, 0, "开机自动启动", var_autostart),
        (0, 1, "创建桌面快捷方式", var_desktop),
        (1, 0, "开始菜单与通知标识", var_startmenu),
        (1, 1, "TortoiseSVN 提交后 Hook", var_hook),
    )
    for r_idx, c_idx, label, var in opts_meta:
        cell = tk.Frame(grid_sys, bg=ui.BG_SURFACE)
        cell.grid(row=r_idx, column=c_idx, sticky="ew",
                  padx=(0 if c_idx == 0 else 16, 0), pady=(0 if r_idx == 0 else 10, 0))
        tk.Label(cell, text=label, font=ui.FONT_BODY, fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(side="left")
        ui.ToggleSwitch(cell, var, scale=scale).pack(side="right")

    # Footer bar
    tk.Frame(root, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x")
    footer = tk.Frame(root, bg=ui.BG_APP, padx=24, pady=14)
    footer.pack(fill="x", side="bottom")

    def _on_install_click():
        options = {
            "autostart": bool(var_autostart.get()),
            "desktop": bool(var_desktop.get()),
            "startmenu": bool(var_startmenu.get()),
            "hook": bool(var_hook.get()),
        }
        save_and_install(
            api_key_entry.get().strip(),
            model_combo.get().strip() or "deepseek-flash",
            th_var.get(),
            scan_dir_entry.get().strip(),
            10,
            options,
            parent_window=root,
        )

    ui.FlatButton(
        footer, "完成配置并启动守护服务", command=_on_install_click,
        variant="primary", font=ui.FONT_BODY_BOLD, padx=20, pady=7,
    ).pack(side="right")
    ui.FlatButton(
        footer, "取消", command=root.destroy,
        variant="ghost", font=ui.FONT_BODY, padx=14, pady=7,
    ).pack(side="right", padx=(0, 8))

    root.update_idletasks()
    ui.apply_window_chrome(root, caption_color=ui.BG_APP)
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    run_gui()
