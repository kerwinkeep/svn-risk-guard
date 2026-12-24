"""SVN Risk Guard Control Center — Obsidian Slate minimalist UI."""
import ctypes
import glob
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from contextlib import contextmanager
from copy import deepcopy
from ctypes import wintypes
from queue import Empty, SimpleQueue
from tkinter import filedialog, messagebox, ttk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import model_catalog
import system_manager
import ui_theme as ui
from app_version import VERSION

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
RULES_PATH = os.path.join(BASE_DIR, "ai_rules.md")
LOG_PATH = os.path.join(BASE_DIR, "svn_monitor.log")

WINDOW_TITLE = "SVN Risk Guard"
LEGACY_WINDOW_TITLES = (
    "SVN Risk Guard - 控制中心与系统设置",
    "\N{SHIELD}\ufe0f SVN Risk Guard - 控制中心与系统设置",
)
WINDOW_MUTEX = r"Local\SVN.RiskGuard.ControlCenter"
WINDOW_WIDTH, WINDOW_HEIGHT = 940, 660

DEFAULT_CONFIG = {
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
    "author_filter": {
        "enabled": False,
        "target_authors": [],
    },
}

DEFAULT_AI_RULES = """# SVN 代码 AI 自然语言审计规则 (ai_rules.md)

> **审计效率与优先级原则**：
> 1. **核心业务与安全隐患（最高优先级）**：涉及支付、权限、账号安全、核心状态流或关键营收逻辑的缺陷，必须在【综合判定】中标记为【高风险】，并进行严密的状态流推演。
> 2. **常规代码变更（高效原则）**：对于日志、文案、UI 样式微调等常规改动，保持简明扼要的摘要分析，避免过度报警。
> 3. **精准把关原则**：如果代码逻辑合规、无真实 Bug，请在【综合判定】中明确标记为【无风险】。

---

## 1. 安全与凭证合规（高优先级）

- 严禁硬编码敏感 API Key、密码、数据库连接字符串、私钥证书（如 `private_key`、`secret_key`、`access_token`）。
- 严禁引入未校验的高危执行语句（如 `eval()`、`exec()`、`DROP TABLE`、危险的 `rm -rf` 或 SQL 拼接注入）。

---

## 2. 生命周期与资源管理

- 监听器、回调、广播接收器、异步任务及第三方组件必须在对应的销毁生命周期（如 `onDestroy` / `close`）中正确解绑与释放。
- 严格排查跨作用域的静态 Context / View 引用，防止内存泄漏；避免同一容器重复绑定或并发触发重复资源加载。

---

## 3. 性能与并发安全

- 严禁在 UI 主线程执行同步耗时操作（如 `Thread.sleep()`、同步大文件 I/O、同步网络请求）。
- 关注共享状态的并发修改、空指针解引用、异常吞没以及前置条件短路导致核心回调未触发的问题。
"""


class ControlCenterApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.scale = ui.get_scale(root)
        ui.configure_ttk_styles(root)

        self.config = self._load_config()
        self.password_visible = False
        self._advanced_ai_panel = None
        llm_init = self.config.get("llm_evaluator", {})
        self._model_catalog, self._model_catalog_fresh = model_catalog.load_cached_catalog(
            llm_init.get("api_base", "https://api.deepseek.com"),
            llm_init.get("model", "deepseek-flash"),
        )
        self._current_effort_levels = []
        self._fetching_models = False
        self._status_timer = None
        self._checking_status = False
        self._status_refresh_requested = False
        self._last_service_status = None
        self._changing_service = False

        self._pages = {}
        self._page_builders = {}
        self._built_pages = set()
        self._nav_items = {}
        self._active_page = None

        self.content = tk.Frame(root, bg=ui.BG_APP)
        self._build_shell()
        self._register_pages()
        self.select_page("ai")

        root.bind("<Control-s>", lambda _: self._save_config(show_feedback=True))
        root.bind("<Control-S>", lambda _: self._save_config(show_feedback=True))

    # ==================== Config I/O ====================

    def _load_config(self) -> dict:
        defaults = deepcopy(DEFAULT_CONFIG)
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for section, values in defaults.items():
                    if section not in data:
                        data[section] = values
                    elif isinstance(values, dict):
                        for k, v in values.items():
                            if k not in data[section]:
                                data[section][k] = v
                return data
            except Exception as e:
                print(f"[WARN] Failed to load config: {e}")
        return defaults

    def _save_config(self, show_feedback: bool = True) -> bool:
        if hasattr(self, "watch_panel") and not self.watch_panel.collect():
            return False
        if "ai" in self._built_pages:
            self._collect_ai_settings()
        if "svn" in self._built_pages:
            self._collect_svn_settings()
        if "rules" in self._built_pages:
            self._collect_rule_settings()
        if "notif" in self._built_pages:
            self._collect_notification_settings()

        try:
            with open(CONFIG_PATH, "w", encoding="utf-8", newline="\r\n") as file:
                json.dump(self.config, file, indent=2, ensure_ascii=False)
                file.write("\n")

            if "rules" in self._built_pages:
                rules_text = self.text_rules.get("1.0", tk.END).strip()
                if rules_text:
                    with open(RULES_PATH, "w", encoding="utf-8", newline="\r\n") as file:
                        file.write(rules_text + "\n")

            if show_feedback:
                self.toast.show("已保存并热重载所有配置", tone="success")
            return True
        except Exception as error:
            if show_feedback:
                self.toast.show(f"保存失败：{error}", tone="error", duration_ms=6000)
            return False

    def _collect_ai_settings(self):
        llm = self.config["llm_evaluator"]
        llm["api_key"] = self.entry_api_key.get().strip()
        llm["enabled"] = bool(self.var_ai_enabled.get() and llm["api_key"])
        llm["model"] = self.combo_model.get().strip() or "deepseek-flash"
        if self._advanced_ai_panel is None:
            return
        llm["api_base"], llm["thinking_level"] = self._ai_connection()
        try:
            llm["request_timeout"] = max(10, int(self.entry_timeout.get().strip()))
        except ValueError:
            llm["request_timeout"] = 120
        try:
            llm["temperature"] = max(0.0, min(2.0, float(self.entry_temp.get().strip())))
        except ValueError:
            llm["temperature"] = 0.1
        llm["full_context_audit"] = bool(self.var_full_context.get())

    def _collect_svn_settings(self):
        svn = self.config["svn"]
        svn["scan_root_dirs"] = self.list_roots.get_items()
        svn["explicit_working_copy_paths"] = self.list_explicit.get_items()
        svn["exclude_patterns"] = self.list_excludes.get_items()
        try:
            svn["scan_max_depth"] = max(1, int(self.entry_depth.get().strip()))
        except ValueError:
            svn["scan_max_depth"] = 3
        try:
            svn["poll_interval_seconds"] = max(3, int(self.entry_interval.get().strip()))
        except ValueError:
            svn["poll_interval_seconds"] = 10
        svn["svn_binary"] = self.entry_svn_bin.get().strip() or "svn"

        af = self.config.setdefault("author_filter", {})
        af["enabled"] = bool(self.var_author_filter.get())
        raw = self.entry_authors.get().strip()
        af["target_authors"] = [a.strip() for a in raw.replace("，", ",").split(",") if a.strip()]

    def _collect_rule_settings(self):
        rules = self.config["rules"]
        rules["sensitive_path_patterns"] = self.list_paths.get_items()

    def _collect_notification_settings(self):
        notif = self.config["notifications"]
        notif["toast_enabled"] = bool(self.var_toast_enabled.get())
        notif["play_sound"] = bool(self.var_play_sound.get())
        notif["auto_open_report_browser"] = bool(self.var_auto_open.get())
        notif["only_high_risk"] = bool(self.var_only_high_risk.get())
        rep = self.config["reports"]
        rep["output_dir"] = self.entry_report_dir.get().strip() or "reports"

    # ==================== Application Shell ====================

    def _build_shell(self):
        # Main horizontal body (sidebar + stage)
        body = tk.Frame(self.content, bg=ui.BG_APP)
        body.pack(fill="both", expand=True)

        # Left Sidebar
        sidebar_w = ui.px(218, self.scale)
        self.sidebar = tk.Frame(body, bg=ui.BG_APP, width=sidebar_w)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        # 1px vertical separator
        tk.Frame(body, bg=ui.BORDER_SUBTLE, width=1).pack(side="left", fill="y")

        # Right workspace stage
        self.stage = tk.Frame(body, bg=ui.BG_CONTENT)
        self.stage.pack(side="left", fill="both", expand=True)

        self._build_sidebar()
        self._build_footer()

    def _build_sidebar(self):
        pad_x = 16
        # Brand header
        brand = tk.Frame(self.sidebar, bg=ui.BG_APP, padx=pad_x, pady=18)
        brand.pack(fill="x")

        mark_size = ui.px(30, self.scale)
        ui.ShieldMark(brand, size=mark_size, bg=ui.BG_APP).pack(side="left", padx=(0, 10))

        brand_text = tk.Frame(brand, bg=ui.BG_APP)
        brand_text.pack(side="left", fill="x", expand=True)
        tk.Label(brand_text, text="SVN Risk Guard", font=ui.FONT_BRAND,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_APP, anchor="w").pack(anchor="w")
        tk.Label(brand_text, text=f"v{VERSION}", font=ui.FONT_SMALL,
                 fg=ui.TEXT_MUTED, bg=ui.BG_APP, anchor="w").pack(anchor="w")

        # Service status pill card
        status_outer = tk.Frame(self.sidebar, bg=ui.BORDER_SUBTLE)
        status_outer.pack(fill="x", padx=pad_x, pady=(0, 16))
        status_card = tk.Frame(status_outer, bg=ui.BG_SURFACE, padx=12, pady=10)
        status_card.pack(fill="both", expand=True, padx=1, pady=1)

        row_top = tk.Frame(status_card, bg=ui.BG_SURFACE)
        row_top.pack(fill="x")
        self.lbl_svc_dot = tk.Label(row_top, text="●", font=(ui.LATIN_FONT, 9),
                                    fg=ui.TEXT_MUTED, bg=ui.BG_SURFACE)
        self.lbl_svc_dot.pack(side="left", padx=(0, 6))
        self.lbl_svc_state = tk.Label(row_top, text="检测服务状态…", font=ui.FONT_BODY_BOLD,
                                      fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE, anchor="w")
        self.lbl_svc_state.pack(side="left", fill="x", expand=True)

        self.lbl_svc_meta = tk.Label(status_card, text="正在连接守护进程", font=ui.FONT_SMALL,
                                     fg=ui.TEXT_MUTED, bg=ui.BG_SURFACE, anchor="w")
        self.lbl_svc_meta.pack(fill="x", pady=(3, 8))

        svc_btns = tk.Frame(status_card, bg=ui.BG_SURFACE)
        svc_btns.pack(fill="x")
        self.btn_toggle_svc = ui.FlatButton(
            svc_btns, "检测中", command=None, variant="secondary",
            font=ui.FONT_SMALL_BOLD, padx=8, pady=4, fill_width=True,
        )
        self.btn_toggle_svc.set_state("disabled")
        self.btn_toggle_svc.pack(side="left", fill="x", expand=True)

        self.btn_restart_svc = ui.FlatButton(
            svc_btns, "重启", command=self._on_restart_service, variant="surface_ghost",
            font=ui.FONT_SMALL, padx=8, pady=4,
        )
        self.btn_restart_svc.pack(side="left", padx=(6, 0))
        self.btn_restart_svc.pack_forget()

        # Navigation section
        tk.Label(self.sidebar, text="工作区", font=ui.FONT_SMALL_BOLD,
                 fg=ui.TEXT_MUTED, bg=ui.BG_APP, anchor="w").pack(
            fill="x", padx=pad_x + 4, pady=(0, 6)
        )

        self.nav_container = tk.Frame(self.sidebar, bg=ui.BG_APP)
        self.nav_container.pack(fill="x", padx=10)

        nav_defs = (
            ("ai", "AI 审计"),
            ("svn", "审计仓库"),
            ("watch", "提交提醒"),
            ("rules", "审计规则"),
            ("notif", "通知与报告"),
            ("system", "系统与运维"),
        )
        for key, label in nav_defs:
            self._create_nav_item(key, label)

        # Bottom quick action in sidebar
        bottom = tk.Frame(self.sidebar, bg=ui.BG_APP, padx=pad_x, pady=14)
        bottom.pack(side="bottom", fill="x")
        tk.Frame(bottom, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x", pady=(0, 12))
        ui.FlatButton(
            bottom, "主动代码审查", command=self._open_manual_audit_dialog,
            variant="accent_subtle", font=ui.FONT_BODY_BOLD, padx=12, pady=7,
            fill_width=True,
        ).pack(fill="x")

    def _create_nav_item(self, key: str, label: str):
        row = tk.Frame(self.nav_container, bg=ui.BG_APP, cursor="hand2")
        row.pack(fill="x", pady=2)

        rail = tk.Frame(row, bg=ui.BG_APP, width=3)
        rail.pack(side="left", fill="y", pady=5)

        lbl = tk.Label(
            row, text=label, font=ui.FONT_BODY, fg=ui.TEXT_SECONDARY,
            bg=ui.BG_APP, anchor="w", padx=12, pady=8, cursor="hand2",
        )
        lbl.pack(side="left", fill="x", expand=True)

        self._nav_items[key] = (row, rail, lbl)

        def on_enter(_):
            if self._active_page != key:
                row.configure(bg=ui.BG_SURFACE)
                rail.configure(bg=ui.BG_SURFACE)
                lbl.configure(bg=ui.BG_SURFACE, fg=ui.TEXT_PRIMARY)

        def on_leave(_):
            if self._active_page != key:
                row.configure(bg=ui.BG_APP)
                rail.configure(bg=ui.BG_APP)
                lbl.configure(bg=ui.BG_APP, fg=ui.TEXT_SECONDARY)

        def on_click(_):
            self.select_page(key)

        for w in (row, rail, lbl):
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", on_click)

    def _build_footer(self):
        tk.Frame(self.content, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x")
        footer = tk.Frame(self.content, bg=ui.BG_APP, padx=22, pady=12)
        footer.pack(fill="x", side="bottom")

        self.toast = ui.ToastBanner(footer, bg=ui.BG_APP)
        self.toast.pack(side="left", fill="x", expand=True)
        self.toast.show("Ctrl+S 快速保存并应用配置", tone="muted", duration_ms=0)

        ui.FlatButton(
            footer, "保存并应用", command=lambda: self._save_config(show_feedback=True),
            variant="primary", font=ui.FONT_BODY_BOLD, padx=18, pady=6,
        ).pack(side="right", padx=(8, 0))
        ui.FlatButton(
            footer, "关闭", command=self.root.destroy,
            variant="ghost", font=ui.FONT_BODY, padx=14, pady=6,
        ).pack(side="right")

    # ==================== Navigation & Lazy Page Registry ====================

    def _register_pages(self):
        self._page_builders = {
            "ai": self._build_page_ai,
            "svn": self._build_page_svn,
            "watch": self._build_page_watch,
            "rules": self._build_page_rules,
            "notif": self._build_page_notif,
            "system": self._build_page_system,
        }

    def select_page(self, key: str):
        if self._active_page == key:
            return
        if self._active_page and self._active_page in self._pages:
            self._pages[self._active_page].pack_forget()

        if key not in self._pages:
            frame = tk.Frame(self.stage, bg=ui.BG_CONTENT)
            self._pages[key] = frame
            self._page_builders[key](frame)
            self._built_pages.add(key)

        self._active_page = key
        self._pages[key].pack(fill="both", expand=True)

        # Update sidebar nav visuals
        for k, (row, rail, lbl) in self._nav_items.items():
            if k == key:
                row.configure(bg=ui.ACCENT_SOFT)
                rail.configure(bg=ui.ACCENT)
                lbl.configure(bg=ui.ACCENT_SOFT, fg=ui.ACCENT, font=ui.FONT_BODY_BOLD)
            else:
                row.configure(bg=ui.BG_APP)
                rail.configure(bg=ui.BG_APP)
                lbl.configure(bg=ui.BG_APP, fg=ui.TEXT_SECONDARY, font=ui.FONT_BODY)

        # Page-specific refresh hooks
        if key == "system":
            if self._last_service_status is not None:
                self._update_system_integration_labels(self._last_service_status)
            self._load_log_tail()
        elif key == "notif":
            self._refresh_recent_reports()

    def _make_page_header(self, parent, title: str, subtitle: str):
        hdr = tk.Frame(parent, bg=ui.BG_CONTENT)
        hdr.pack(fill="x", pady=(0, 16))
        tk.Label(hdr, text=title, font=ui.FONT_PAGE_TITLE,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_CONTENT, anchor="w").pack(anchor="w")
        tk.Label(hdr, text=subtitle, font=ui.FONT_PAGE_SUB,
                 fg=ui.TEXT_SECONDARY, bg=ui.BG_CONTENT, anchor="w").pack(anchor="w", pady=(3, 0))
        return hdr

    # ==================== Service Status Polling ====================

    def _refresh_service_status(self):
        if self._status_timer is not None:
            self.root.after_cancel(self._status_timer)
            self._status_timer = None
        if self._changing_service:
            return
        if self._checking_status:
            self._status_refresh_requested = True
            return

        self._checking_status = True
        self._status_refresh_requested = False
        updates = SimpleQueue()

        def read_status():
            try:
                status = system_manager.get_service_status()
            except Exception:
                status = None
            updates.put(status)

        def apply_status():
            try:
                status = updates.get_nowait()
            except Empty:
                self.root.after(30, apply_status)
                return

            self._checking_status = False
            if self._changing_service:
                return
            if self._status_refresh_requested:
                self._refresh_service_status()
                return
            if status is None:
                self.lbl_svc_dot.configure(fg=ui.TEXT_MUTED)
                self.lbl_svc_state.configure(text="状态不可用", fg=ui.TEXT_SECONDARY)
                self.lbl_svc_meta.configure(text="请检查系统权限")
            else:
                self._display_service_status(status)
            self._status_timer = self.root.after(3000, self._refresh_service_status)

        threading.Thread(target=read_status, daemon=True).start()
        self.root.after(30, apply_status)

    def _display_service_status(self, status: dict):
        if status["running"]:
            self.lbl_svc_dot.configure(fg=ui.SUCCESS)
            self.lbl_svc_state.configure(text="守护运行中", fg=ui.TEXT_PRIMARY)
            pid_text = f"PID {status['pid']}" if status.get("pid") else "托盘常驻"
            self.lbl_svc_meta.configure(text=f"{pid_text}  ·  监控 {status['repo_count']} 个仓库")
            self.btn_toggle_svc.configure(
                text="停止服务", variant="danger_subtle",
                command=self._on_stop_service, state="normal",
            )
            if not self.btn_restart_svc.winfo_ismapped():
                self.btn_restart_svc.pack(side="left", padx=(6, 0))
            self.btn_restart_svc.set_state("normal")
        else:
            self.lbl_svc_dot.configure(fg=ui.TEXT_MUTED)
            self.lbl_svc_state.configure(text="服务已停止", fg=ui.TEXT_SECONDARY)
            self.lbl_svc_meta.configure(text="点击下方按钮启动后台监控")
            self.btn_toggle_svc.configure(
                text="启动服务", variant="primary",
                command=self._on_start_service, state="normal",
            )
            self.btn_restart_svc.pack_forget()

        self._last_service_status = status
        if "system" in self._built_pages:
            self._update_system_integration_labels(status)

    def _on_start_service(self):
        if not self._save_config(show_feedback=False):
            return
        self._changing_service = True
        self.lbl_svc_dot.configure(fg=ui.ACCENT)
        self.lbl_svc_state.configure(text="正在启动…", fg=ui.ACCENT)
        self.btn_toggle_svc.configure(state="disabled", text="启动中…")

        def _worker():
            system_manager.start_service()
            def _done():
                self._changing_service = False
                self.toast.show("后台守护服务已启动", tone="success")
                self._refresh_service_status()
            self.root.after(500, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_stop_service(self):
        self._changing_service = True
        self.lbl_svc_dot.configure(fg=ui.TEXT_MUTED)
        self.lbl_svc_state.configure(text="正在停止…", fg=ui.TEXT_SECONDARY)
        self.btn_toggle_svc.configure(state="disabled", text="停止中…")
        self.btn_restart_svc.set_state("disabled")

        def _worker():
            system_manager.stop_service()
            def _done():
                self._changing_service = False
                self.toast.show("后台守护服务已停止", tone="info")
                self._refresh_service_status()
            self.root.after(500, _done)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_restart_service(self):
        if not self._save_config(show_feedback=False):
            return
        self._changing_service = True
        self.lbl_svc_dot.configure(fg=ui.ACCENT)
        self.lbl_svc_state.configure(text="正在重启…", fg=ui.ACCENT)
        self.btn_toggle_svc.set_state("disabled")
        self.btn_restart_svc.set_state("disabled")

        def _worker():
            system_manager.restart_service()
            def _done():
                self._changing_service = False
                self.toast.show("服务已重启并加载最新配置", tone="success")
                self._refresh_service_status()
            self.root.after(800, _done)

        threading.Thread(target=_worker, daemon=True).start()

    # ==================== Page 1: AI Audit ====================

    def _build_page_ai(self, container: tk.Frame):
        scroll = ui.ScrollablePage(container)
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.inner, bg=ui.BG_CONTENT, padx=28, pady=22)
        body.pack(fill="both", expand=True)

        self._make_page_header(body, "AI 审计", "配置模型凭证、可用推理模型与审查参数（支持 DeepSeek 及 OpenAI 兼容接口）")
        llm = self.config.get("llm_evaluator", {})

        # Card 1: Credentials & Model
        card = ui.Card(body, title="模型与凭证", subtitle="启用后自动分析每次代码提交的 Diff 与潜在业务风险")
        card.pack(fill="x", pady=(0, 14))

        self.var_ai_enabled = tk.BooleanVar(value=bool(llm.get("enabled", True) and llm.get("api_key")))
        row_en = ui.SettingRow(
            card.body, "启用 AI 自动审计",
            "向配置的 API 端点发送提交 Diff 并生成风险评估结论",
        )
        row_en.pack(fill="x", pady=(0, 14))
        ui.ToggleSwitch(row_en.right, self.var_ai_enabled, scale=self.scale).pack()

        tk.Frame(card.body, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x", pady=(0, 14))

        # API Key
        tk.Label(card.body, text="API Key（DeepSeek / OpenAI 兼容）", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
        key_row = tk.Frame(card.body, bg=ui.BG_SURFACE)
        key_row.pack(fill="x", pady=(0, 14))

        self.entry_api_key = ui.StyledEntry(key_row, show="*", mono=True)
        self.entry_api_key.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_api_key.set(llm.get("api_key", ""))

        self.btn_eye = ui.FlatButton(
            key_row, "显示", command=self._toggle_password,
            variant="secondary", font=ui.FONT_SMALL, padx=10, pady=6,
        )
        self.btn_eye.pack(side="left", padx=(0, 6))
        ui.FlatButton(
            key_row, "粘贴", command=self._paste_api_key,
            variant="secondary", font=ui.FONT_SMALL, padx=10, pady=6,
        ).pack(side="left")

        # Model selection
        model_hdr = tk.Frame(card.body, bg=ui.BG_SURFACE)
        model_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(model_hdr, text="推理模型", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(side="left")
        self.lbl_model_source = tk.Label(
            model_hdr, text="", font=ui.FONT_SMALL,
            fg=ui.TEXT_MUTED, bg=ui.BG_SURFACE, anchor="e",
        )
        self.lbl_model_source.pack(side="right")

        model_row = tk.Frame(card.body, bg=ui.BG_SURFACE)
        model_row.pack(fill="x", pady=(0, 14))

        self.combo_model = ttk.Combobox(
            model_row,
            values=self._model_catalog.model_ids(),
            font=ui.FONT_BODY,
            style="Dark.TCombobox",
        )
        self.combo_model.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.combo_model.set(llm.get("model", "deepseek-flash"))
        self.combo_model.bind("<<ComboboxSelected>>", lambda _e: self._sync_thinking_options_for_model())
        self.combo_model.bind("<FocusOut>", lambda _e: self._sync_thinking_options_for_model())
        self.combo_model.bind("<Return>", lambda _e: self._sync_thinking_options_for_model())
        # Prevent mouse wheel scrolling on the page from accidentally switching models
        self.combo_model.bind("<MouseWheel>", lambda e: (scroll._on_mousewheel(e), "break")[1])

        self.btn_refresh_models = ui.FlatButton(
            model_row, "刷新模型", command=lambda: self._refresh_models_async(silent=False, force_public=True),
            variant="secondary", font=ui.FONT_SMALL, padx=10, pady=6,
        )
        self.btn_refresh_models.pack(side="left")
        self._update_model_source_label(from_cache=self._model_catalog_fresh)

        # Connectivity test bar
        test_bar = tk.Frame(card.body, bg=ui.BG_INPUT, padx=12, pady=10)
        test_bar.pack(fill="x")
        self.btn_test_api = ui.FlatButton(
            test_bar, "测试 API 连通性", command=self._on_test_api,
            variant="accent_subtle", font=ui.FONT_BODY_BOLD, padx=14, pady=5,
        )
        self.btn_test_api.pack(side="left")

        self.lbl_test_result = tk.Label(
            test_bar, text="发送探针请求以校验密钥与模型可用性",
            font=ui.FONT_SMALL, fg=ui.TEXT_MUTED, bg=ui.BG_INPUT, anchor="w",
        )
        self.lbl_test_result.pack(side="left", padx=(12, 0), fill="x", expand=True)

        # Collapsible Advanced Settings
        adv_bar = tk.Frame(body, bg=ui.BG_CONTENT)
        adv_bar.pack(fill="x", pady=(2, 8))
        self.btn_advanced_ai = ui.FlatButton(
            adv_bar, "展开高级推理参数  ›", command=self._toggle_advanced_ai,
            variant="ghost", font=ui.FONT_BODY_BOLD, padx=10, pady=5,
        )
        self.btn_advanced_ai.pack(side="left")

        self._adv_container = tk.Frame(body, bg=ui.BG_CONTENT)
        # Only query network automatically when local 24h cache is absent or expired
        if not self._model_catalog_fresh:
            self.root.after(120, lambda: self._refresh_models_async(silent=True))

    def _toggle_advanced_ai(self):
        if self._advanced_ai_panel is None:
            card = ui.Card(self._adv_container, title="高级推理参数")
            card.pack(fill="x")
            self._advanced_ai_panel = card
            self._build_advanced_ai(card.body)

        if self._adv_container.winfo_manager() == "pack":
            self._adv_container.pack_forget()
            self.btn_advanced_ai.set_text("展开高级推理参数  ›")
        else:
            self._adv_container.pack(fill="x", pady=(0, 12))
            self.btn_advanced_ai.set_text("收起高级推理参数  ⌄")

    def _build_advanced_ai(self, panel: tk.Frame):
        llm = self.config["llm_evaluator"]
        grid = tk.Frame(panel, bg=ui.BG_SURFACE)
        grid.pack(fill="x", pady=(0, 10))
        grid.columnconfigure(0, weight=3)
        grid.columnconfigure(1, weight=1)

        tk.Label(grid, text="API Base URL", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=0, column=0, sticky="w", padx=(0, 12), pady=(0, 5))
        tk.Label(grid, text="请求超时（秒）", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=0, column=1, sticky="w", pady=(0, 5))

        self.entry_api_base = ui.StyledEntry(grid, mono=True)
        self.entry_api_base.grid(row=1, column=0, sticky="ew", padx=(0, 12), pady=(0, 12))
        self.entry_api_base.set(llm.get("api_base", "https://api.deepseek.com"))
        self.entry_api_base.entry.bind("<FocusOut>", lambda _e: self._on_api_base_changed())
        self.entry_api_base.entry.bind("<Return>", lambda _e: self._on_api_base_changed())
        self._last_queried_base = llm.get("api_base", "https://api.deepseek.com").strip()

        self.entry_timeout = ui.StyledEntry(grid, mono=True)
        self.entry_timeout.grid(row=1, column=1, sticky="ew", pady=(0, 12))
        self.entry_timeout.set(str(llm.get("request_timeout", 120)))

        tk.Label(grid, text="思考强度（Reasoning Effort）", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=2, column=0, sticky="w", padx=(0, 12), pady=(0, 5))
        tk.Label(grid, text="采样温度 Temperature（0.0 - 2.0）", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(row=2, column=1, sticky="w", pady=(0, 5))

        cur_th = (llm.get("thinking_level") or "high").strip().lower()
        cur_model = self.combo_model.get().strip() or llm.get("model", "deepseek-flash")
        init_levels, init_default, _, _ = model_catalog.get_model_effort_info(
            self._model_catalog, cur_model, self._current_api_base()
        )
        init_picked = model_catalog.pick_best_effort(cur_th, init_levels, init_default) if init_levels else ""
        self.var_thinking = tk.StringVar(value=init_picked)
        self.seg_thinking = ui.SegmentedControl(
            grid,
            [(lvl, lvl) for lvl in init_levels],
            self.var_thinking,
        )
        self.seg_thinking.grid(row=3, column=0, sticky="ew", padx=(0, 12))

        self.entry_temp = ui.StyledEntry(grid, mono=True)
        self.entry_temp.grid(row=3, column=1, sticky="ew")
        self.entry_temp.set(str(llm.get("temperature", 0.1)))

        self.lbl_effort_hint = tk.Label(
            panel, text="", font=ui.FONT_SMALL, fg=ui.TEXT_MUTED,
            bg=ui.BG_SURFACE, anchor="w", justify="left",
        )
        self.lbl_effort_hint.pack(fill="x", pady=(0, 4))

        self.lbl_temp_hint = tk.Label(
            panel,
            text="采样温度控制输出随机性（0.0 最确定，代码审计建议 0.0 - 0.2）；开启思考模式时部分推理模型（如 DeepSeek）会忽略此参数。",
            font=ui.FONT_SMALL, fg=ui.TEXT_MUTED, bg=ui.BG_SURFACE,
            anchor="w", justify="left", wraplength=ui.px(600, self.scale),
        )
        self.lbl_temp_hint.pack(fill="x", pady=(0, 10))

        self._sync_thinking_options_for_model()

        self.var_full_context = tk.BooleanVar(value=bool(llm.get("full_context_audit", True)))
        row_fc = ui.SettingRow(
            panel, "主动审查提取广告核心切片",
            "手动触发项目级审查时自动抽取关键广告逻辑上下文供模型分析",
            divider=True,
        )
        row_fc.pack(fill="x", pady=(4, 0))
        ui.ToggleSwitch(row_fc.right, self.var_full_context, scale=self.scale).pack()

    def _current_api_base(self) -> str:
        if self._advanced_ai_panel is not None and hasattr(self, "entry_api_base"):
            return self.entry_api_base.get().strip() or "https://api.deepseek.com"
        return self.config["llm_evaluator"].get("api_base") or "https://api.deepseek.com"

    def _on_api_base_changed(self):
        new_base = self._current_api_base()
        if new_base != getattr(self, "_last_queried_base", ""):
            self._last_queried_base = new_base
            cached, fresh = model_catalog.load_cached_catalog(new_base, self.combo_model.get().strip())
            self._model_catalog = cached
            self._model_catalog_fresh = fresh
            ids = cached.model_ids()
            selected = self.combo_model.get().strip()
            vals = [selected] + ids if selected and selected not in ids else ids
            if vals:
                self.combo_model.configure(values=vals)
            self._update_model_source_label(from_cache=fresh)
            self._sync_thinking_options_for_model()
            if not fresh:
                self._refresh_models_async(silent=True)

    def _source_display(self, source: str) -> str:
        mapping = {
            "provider": "服务商 /models 接口",
            "provider+models.dev": "服务商 /models + models.dev",
            "models.dev": "models.dev 公开目录",
            "fallback": "离线默认",
        }
        return mapping.get(source, source or "离线默认")

    def _update_model_source_label(self, from_cache: bool = False, silent: bool = True):
        if not hasattr(self, "lbl_model_source"):
            return
        cat = self._model_catalog
        ids = cat.model_ids()
        src_text = self._source_display(cat.source)
        if cat.source != "fallback":
            suffix = "（本地缓存）" if from_cache else ""
            self.lbl_model_source.configure(
                text=f"已同步 {len(ids)} 个模型 · {src_text}{suffix}",
                fg=ui.TEXT_MUTED,
            )
        else:
            err_hint = f"（{cat.error.splitlines()[0][:36]}）" if cat.error else ""
            self.lbl_model_source.configure(
                text=f"{src_text}{err_hint}",
                fg=ui.WARNING if not silent else ui.TEXT_MUTED,
            )

    def _sync_thinking_options_for_model(self):
        if not hasattr(self, "seg_thinking"):
            return
        model_id = self.combo_model.get().strip() or self.config["llm_evaluator"].get("model", "deepseek-flash")
        base = self._current_api_base()
        levels, default_effort, source, supports_temp = model_catalog.get_model_effort_info(
            self._model_catalog, model_id, base
        )
        self._current_effort_levels = list(levels)

        if levels:
            picked = model_catalog.pick_best_effort(self.var_thinking.get(), levels, default_effort)
            self.var_thinking.set(picked)
            self.seg_thinking.set_options([(lvl, lvl) for lvl in levels], enabled=True)
            self.lbl_effort_hint.configure(
                text=f"Reasoning Effort（{model_id}）：{' / '.join(levels)} · 来源：{self._source_display(source)}",
                fg=ui.TEXT_MUTED,
            )
        else:
            self.var_thinking.set("")
            self.seg_thinking.set_options([], enabled=False, empty_text="not supported")
            self.lbl_effort_hint.configure(
                text=f"{model_id} 未声明支持 reasoning_effort（请求时将自动省略）· 来源：{self._source_display(source)}",
                fg=ui.TEXT_MUTED,
            )

        if supports_temp is False:
            self.lbl_temp_hint.configure(
                text="该模型在能力目录中标记为不支持 temperature 参数（请求时如服务端拒绝将自动忽略此参数）。"
            )
        else:
            self.lbl_temp_hint.configure(
                text="采样温度控制输出随机性（0.0 最确定，代码审计建议 0.0 - 0.2）；开启思考模式时部分推理模型（如 DeepSeek）会忽略此参数。"
            )

    def _refresh_models_async(self, silent: bool = False, force_public: bool = False):
        if self._fetching_models or not hasattr(self, "combo_model"):
            return
        self._fetching_models = True
        key = self.entry_api_key.get().strip()
        base = self._current_api_base()
        cur_model = self.combo_model.get().strip()
        self._last_queried_base = base

        if hasattr(self, "btn_refresh_models"):
            self.btn_refresh_models.set_state("disabled")
        if hasattr(self, "lbl_model_source"):
            self.lbl_model_source.configure(text="正在查询可用模型…", fg=ui.ACCENT)

        def _worker():
            catalog = model_catalog.resolve_catalog(
                api_base=base,
                api_key=key,
                current_model=cur_model,
                allow_public_catalog=True,
                force_refresh=force_public,
                timeout=12,
            )

            def _apply():
                self._fetching_models = False
                if hasattr(self, "btn_refresh_models"):
                    self.btn_refresh_models.set_state("normal")
                self._model_catalog = catalog
                self._model_catalog_fresh = catalog.source != "fallback"
                ids = catalog.model_ids()
                selected = self.combo_model.get().strip()
                if selected and selected not in ids:
                    values = [selected] + ids
                else:
                    values = ids
                if values:
                    self.combo_model.configure(values=values)
                    if not selected:
                        self.combo_model.set(values[0])

                src_text = self._source_display(catalog.source)
                self._update_model_source_label(from_cache=False, silent=silent)
                if catalog.source != "fallback":
                    if not silent:
                        self.toast.show(f"已从{src_text}同步 {len(ids)} 个模型", tone="success")
                else:
                    if not silent:
                        self.toast.show("在线拉取失败，已使用离线默认列表", tone="warning")

                self._sync_thinking_options_for_model()

            try:
                self.root.after(0, _apply)
            except Exception:
                self._fetching_models = False

        threading.Thread(target=_worker, daemon=True).start()

    def _ai_connection(self):
        if self._advanced_ai_panel is None:
            llm = self.config["llm_evaluator"]
            return (
                llm.get("api_base") or "https://api.deepseek.com",
                llm.get("thinking_level", "high"),
            )
        base = self.entry_api_base.get().strip() or "https://api.deepseek.com"
        effort = self.var_thinking.get().strip().lower() if self._current_effort_levels else ""
        return base, effort

    def _toggle_password(self):
        self.password_visible = not self.password_visible
        self.entry_api_key.set_show("" if self.password_visible else "*")
        self.btn_eye.set_text("隐藏" if self.password_visible else "显示")

    def _paste_api_key(self):
        try:
            txt = self.root.clipboard_get().strip()
            if txt:
                self.entry_api_key.set(txt)
                self.toast.show("已从剪贴板粘贴 API Key", tone="info")
                self._refresh_models_async(silent=True)
        except Exception:
            pass

    def _on_test_api(self):
        key = self.entry_api_key.get().strip()
        base, th = self._ai_connection()
        model = self.combo_model.get().strip() or "deepseek-flash"
        if not key:
            self.lbl_test_result.configure(text="请先输入 API Key", fg=ui.WARNING)
            return

        self.lbl_test_result.configure(text="正在连接 API 端点…", fg=ui.ACCENT)
        self.btn_test_api.set_state("disabled")

        def _worker():
            res = system_manager.test_deepseek_api(key, base, model, th)
            def _update():
                self.btn_test_api.set_state("normal")
                if res["success"]:
                    self.lbl_test_result.configure(
                        text=f"● 连通正常 · {res['latency_ms']} ms · {res['model']}",
                        fg=ui.SUCCESS,
                    )
                    self.toast.show(f"API 连通成功 ({res['latency_ms']} ms)", tone="success")
                    if self._model_catalog.source == "fallback":
                        self._refresh_models_async(silent=True)
                else:
                    err = str(res["error"]).splitlines()[0][:64]
                    self.lbl_test_result.configure(
                        text=f"● 连接失败 ({res['latency_ms']} ms)：{err}",
                        fg=ui.DANGER,
                    )
                    self.toast.show("API 连通测试失败，请检查密钥与网络", tone="error")
            self.root.after(0, _update)

        threading.Thread(target=_worker, daemon=True).start()

    # ==================== Page 2: SVN Repositories ====================

    def _build_page_svn(self, container: tk.Frame):
        scroll = ui.ScrollablePage(container)
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.inner, bg=ui.BG_CONTENT, padx=28, pady=22)
        body.pack(fill="both", expand=True)

        self._make_page_header(body, "审计仓库", "配置本地 SVN 工作副本扫描范围、排除规则与提交者过滤")
        svn = self.config.get("svn", {})

        # Card 1: Directories & Excludes
        c_dirs = ui.Card(body, title="工作副本发现")
        c_dirs.pack(fill="x", pady=(0, 14))

        self.list_roots = ui.EditableList(
            c_dirs.body, "递归扫描根目录", svn.get("scan_root_dirs", []),
            on_add=self._add_root_dir,
            subtitle="自动发现目录下的所有 .svn 工作副本",
            height=3,
        )
        self.list_roots.pack(fill="x", pady=(0, 14))

        self.list_explicit = ui.EditableList(
            c_dirs.body, "显式工作副本目录", svn.get("explicit_working_copy_paths", []),
            on_add=self._add_explicit_dir,
            subtitle="单独纳入监控的工作副本根目录（可选）",
            height=3,
        )
        self.list_explicit.pack(fill="x", pady=(0, 14))

        self.list_excludes = ui.EditableList(
            c_dirs.body, "排除路径模式", svn.get("exclude_patterns", []),
            on_add=self._add_exclude_pattern,
            subtitle="支持通配符（如 *build*）与正则表达式",
            mono=True, height=4,
        )
        self.list_excludes.pack(fill="x")

        # Card 2: Polling & Binary
        c_poll = ui.Card(body, title="轮询与客户端")
        c_poll.pack(fill="x", pady=(0, 14))

        grid = tk.Frame(c_poll.body, bg=ui.BG_SURFACE)
        grid.pack(fill="x")
        for col in range(3):
            grid.columnconfigure(col, weight=1)

        labels = ("轮询间隔（秒）", "最大扫描深度", "SVN 可执行程序")
        for col, text in enumerate(labels):
            tk.Label(grid, text=text, font=ui.FONT_BODY_BOLD,
                     fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).grid(
                row=0, column=col, sticky="w", padx=(0 if col == 0 else 12, 0), pady=(0, 5)
            )

        self.entry_interval = ui.StyledEntry(grid, mono=True)
        self.entry_interval.grid(row=1, column=0, sticky="ew")
        self.entry_interval.set(str(svn.get("poll_interval_seconds", 10)))

        self.entry_depth = ui.StyledEntry(grid, mono=True)
        self.entry_depth.grid(row=1, column=1, sticky="ew", padx=(12, 0))
        self.entry_depth.set(str(svn.get("scan_max_depth", 3)))

        self.entry_svn_bin = ui.StyledEntry(grid, mono=True)
        self.entry_svn_bin.grid(row=1, column=2, sticky="ew", padx=(12, 0))
        self.entry_svn_bin.set(svn.get("svn_binary", "svn"))

        # Card 3: Author Filter
        af = self.config.get("author_filter", {})
        c_auth = ui.Card(body, title="提交者过滤")
        c_auth.pack(fill="x", pady=(0, 10))

        self.var_author_filter = tk.BooleanVar(value=bool(af.get("enabled", False)))
        row_af = ui.SettingRow(
            c_auth.body, "仅审计指定作者的提交",
            "开启后后台 AI 仅审查名单中的提交者，不影响「提交提醒」订阅规则",
        )
        row_af.pack(fill="x", pady=(0, 12))
        ui.ToggleSwitch(row_af.right, self.var_author_filter, scale=self.scale).pack()

        tk.Label(c_auth.body, text="目标用户名（多个用逗号分隔）", font=ui.FONT_SMALL,
                 fg=ui.TEXT_SECONDARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
        af_input = tk.Frame(c_auth.body, bg=ui.BG_SURFACE)
        af_input.pack(fill="x")

        self.entry_authors = ui.StyledEntry(af_input, mono=True)
        self.entry_authors.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_authors.set(", ".join(af.get("target_authors", [])))

        self.btn_detect_authors = ui.FlatButton(
            af_input, "探测活跃作者", command=self._auto_detect_authors,
            variant="accent_subtle", font=ui.FONT_SMALL_BOLD, padx=12, pady=6,
        )
        self.btn_detect_authors.pack(side="right")

    def _add_root_dir(self):
        d = filedialog.askdirectory(title="选择递归扫描根目录", parent=self.root)
        if d:
            self.list_roots.add_item(d.replace("/", "\\"))

    def _add_explicit_dir(self):
        d = filedialog.askdirectory(title="选择 SVN 工作副本目录", parent=self.root)
        if d:
            self.list_explicit.add_item(d.replace("/", "\\"))

    def _add_exclude_pattern(self):
        val = ui.ask_dark_string(
            self.root, "添加排除模式",
            "输入要排除的目录通配符或正则表达式（例如 *build* 或 .*\\.git.*）",
            mono=True,
        )
        if val:
            self.list_excludes.add_item(val)

    def _auto_detect_authors(self):
        self.btn_detect_authors.configure(state="disabled", text="探测中…")
        self.toast.show("正在读取本地仓库最近提交作者…", tone="info", duration_ms=0)

        def _worker():
            try:
                import xml.etree.ElementTree as ET
                from svn_listener import SVNListener

                listener = SVNListener(self.config)
                repos = listener.discover_repositories()
                authors = set()
                for r in repos[:8]:
                    out = listener._run_svn_cmd(["log", "-l", "15", "--xml"], cwd=r)
                    if out:
                        try:
                            root_el = ET.fromstring(out)
                            for entry in root_el.findall("logentry"):
                                author = entry.findtext("author")
                                if author and author.strip():
                                    authors.add(author.strip())
                        except Exception:
                            pass

                def _done():
                    self.btn_detect_authors.configure(state="normal", text="探测活跃作者")
                    if authors:
                        sorted_a = sorted(authors)
                        self.entry_authors.set(", ".join(sorted_a))
                        self.var_author_filter.set(True)
                        self.toast.show(f"已提取 {len(sorted_a)} 位活跃作者，请按需删减后保存", tone="success")
                    else:
                        self.toast.show("未读取到近期提交记录，请手动输入用户名", tone="warning")

                self.root.after(0, _done)
            except Exception as exc:
                def _err():
                    self.btn_detect_authors.configure(state="normal", text="探测活跃作者")
                    self.toast.show(f"探测作者失败：{exc}", tone="error")
                self.root.after(0, _err)

        threading.Thread(target=_worker, daemon=True).start()

    # ==================== Page 3: Commit Watch ====================

    def _build_page_watch(self, container: tk.Frame):
        from watch_panel import WatchPanel
        self.watch_panel = WatchPanel(self, container)

    # ==================== Page 4: Audit Rules ====================

    def _build_page_rules(self, container: tk.Frame):
        scroll = ui.ScrollablePage(container)
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.inner, bg=ui.BG_CONTENT, padx=28, pady=22)
        body.pack(fill="both", expand=True)

        self._make_page_header(body, "审计规则", "管理 AI 自然语言业务规范与敏感文件路径匹配")
        rules = self.config.get("rules", {})

        # Card 1: ai_rules.md editor
        c_md = ui.Card(body, title="自然语言规则库 (ai_rules.md)",
                       subtitle="模型推理时会将以下规范作为核心业务准则")
        c_md.pack(fill="x", pady=(0, 14))

        ui.FlatButton(
            c_md.header, "恢复默认规则", command=self._restore_default_rules,
            variant="surface_ghost", font=ui.FONT_SMALL, padx=10, pady=4,
        ).pack(side="right")

        editor_border = tk.Frame(c_md.body, bg=ui.BORDER_SUBTLE)
        editor_border.pack(fill="both", expand=True)
        editor_inner = tk.Frame(editor_border, bg=ui.BG_CODE)
        editor_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.text_rules = tk.Text(
            editor_inner,
            bg=ui.BG_CODE,
            fg=ui.TEXT_PRIMARY,
            insertbackground=ui.ACCENT,
            selectbackground=ui.ACCENT_SOFT,
            selectforeground=ui.TEXT_PRIMARY,
            font=ui.FONT_MONO,
            height=14,
            wrap="word",
            relief="flat",
            bd=0,
            padx=12,
            pady=10,
            spacing1=2,
            spacing3=2,
        )
        sb = ttk.Scrollbar(editor_inner, orient="vertical", command=self.text_rules.yview,
                           style="Dark.Vertical.TScrollbar")
        self.text_rules.configure(yscrollcommand=sb.set)
        self.text_rules.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=2, pady=2)

        if os.path.exists(RULES_PATH):
            try:
                with open(RULES_PATH, "r", encoding="utf-8") as rf:
                    self.text_rules.insert("1.0", rf.read())
            except Exception:
                pass

        # Card 2: Sensitive Path Patterns
        c_pat = ui.Card(body, title="敏感路径正则")
        c_pat.pack(fill="x", pady=(0, 10))
        self.list_paths = ui.EditableList(
            c_pat.body, "匹配路径列表", rules.get("sensitive_path_patterns", []),
            on_add=self._add_path_pattern,
            subtitle="命中以下正则的变更文件会在审计报告中标记为敏感路径变更",
            mono=True, height=5,
        )
        self.list_paths.pack(fill="x")

    def _add_path_pattern(self):
        val = ui.ask_dark_string(
            self.root, "添加敏感路径正则",
            "输入正则表达式（例如 .*ad.* 或 .*AndroidManifest\\.xml）",
            mono=True,
        )
        if val:
            self.list_paths.add_item(val)

    def _restore_default_rules(self):
        if messagebox.askyesno(
            "恢复默认规则",
            "确定要将 ai_rules.md 恢复为默认内容吗？当前未保存的自定义修改将被替换。",
            parent=self.root,
        ):
            self.text_rules.delete("1.0", tk.END)
            self.text_rules.insert("1.0", DEFAULT_AI_RULES)
            self.toast.show("已填充默认规则，点击保存后生效", tone="info")

    # ==================== Page 5: Notifications & Reports ====================

    def _build_page_notif(self, container: tk.Frame):
        scroll = ui.ScrollablePage(container)
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.inner, bg=ui.BG_CONTENT, padx=28, pady=22)
        body.pack(fill="both", expand=True)

        self._make_page_header(body, "通知与报告", "控制桌面提醒策略、输出目录与历史审计报告")
        notif = self.config.get("notifications", {})
        rep = self.config.get("reports", {})

        # Card 1: Notification toggles
        c_notif = ui.Card(body, title="桌面通知行为")
        c_notif.pack(fill="x", pady=(0, 14))

        self.var_toast_enabled = tk.BooleanVar(value=bool(notif.get("toast_enabled", True)))
        self.var_play_sound = tk.BooleanVar(value=bool(notif.get("play_sound", True)))
        self.var_auto_open = tk.BooleanVar(value=bool(notif.get("auto_open_report_browser", True)))
        self.var_only_high_risk = tk.BooleanVar(value=bool(notif.get("only_high_risk", False)))

        rows = (
            ("启用桌面通知与提交卡片", "通过 SVN Risk Guard 标识发送 Windows 通知并显示桌面卡片", self.var_toast_enabled),
            ("通知提示音", "弹出高风险预警或新提交提醒时播放系统提示音", self.var_play_sound),
            ("自动打开高风险报告", "及时发现 HIGH 风险或手动审查完成后自动用浏览器打开 HTML 报告", self.var_auto_open),
            ("仅高风险时推送 AI 预警", "中低风险提交仅保存报告不打扰桌面，不影响「提交提醒」", self.var_only_high_risk),
        )
        for idx, (title, desc, var) in enumerate(rows):
            row = ui.SettingRow(c_notif.body, title, desc, divider=(idx > 0))
            row.pack(fill="x", pady=(0 if idx == 0 else 10, 0))
            ui.ToggleSwitch(row.right, var, scale=self.scale).pack()

        # Card 2: Output folder & recent reports
        c_rep = ui.Card(body, title="HTML 审计报告")
        c_rep.pack(fill="x", pady=(0, 10))

        tk.Label(c_rep.body, text="报告输出目录", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
        dir_row = tk.Frame(c_rep.body, bg=ui.BG_SURFACE)
        dir_row.pack(fill="x", pady=(0, 14))

        self.entry_report_dir = ui.StyledEntry(dir_row, mono=True)
        self.entry_report_dir.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_report_dir.set(rep.get("output_dir", "reports"))

        ui.FlatButton(dir_row, "浏览", command=self._browse_report_dir,
                      variant="secondary", font=ui.FONT_SMALL, padx=10, pady=6).pack(side="left", padx=(0, 6))
        ui.FlatButton(dir_row, "打开目录", command=self._open_reports_folder,
                      variant="accent_subtle", font=ui.FONT_SMALL_BOLD, padx=12, pady=6).pack(side="left")

        tk.Frame(c_rep.body, bg=ui.BORDER_SUBTLE, height=1).pack(fill="x", pady=(0, 12))

        rec_hdr = tk.Frame(c_rep.body, bg=ui.BG_SURFACE)
        rec_hdr.pack(fill="x", pady=(0, 8))
        tk.Label(rec_hdr, text="最近生成的报告", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(side="left")
        ui.FlatButton(rec_hdr, "刷新", command=self._refresh_recent_reports,
                      variant="surface_ghost", font=ui.FONT_SMALL, padx=8, pady=2).pack(side="right")

        self.reports_list_frame = tk.Frame(c_rep.body, bg=ui.BG_SURFACE)
        self.reports_list_frame.pack(fill="x")
        self._refresh_recent_reports()

    def _resolve_report_dir(self) -> str:
        r_dir = self.entry_report_dir.get().strip() if hasattr(self, "entry_report_dir") else self.config.get("reports", {}).get("output_dir", "reports")
        r_dir = r_dir or "reports"
        return r_dir if os.path.isabs(r_dir) else os.path.join(BASE_DIR, r_dir)

    def _refresh_recent_reports(self):
        if not hasattr(self, "reports_list_frame"):
            return
        for child in self.reports_list_frame.winfo_children():
            child.destroy()

        r_dir = self._resolve_report_dir()
        files = []
        if os.path.isdir(r_dir):
            files = sorted(
                glob.glob(os.path.join(r_dir, "*.html")),
                key=os.path.getmtime,
                reverse=True,
            )[:6]

        if not files:
            tk.Label(self.reports_list_frame, text="暂无历史审计报告", font=ui.FONT_SMALL,
                     fg=ui.TEXT_MUTED, bg=ui.BG_SURFACE, pady=8).pack(anchor="w")
            return

        for path in files:
            name = os.path.basename(path)
            row = tk.Frame(self.reports_list_frame, bg=ui.BG_INPUT, padx=10, pady=7, cursor="hand2")
            row.pack(fill="x", pady=2)
            lbl = tk.Label(row, text=name, font=ui.FONT_MONO_SMALL, fg=ui.TEXT_PRIMARY,
                           bg=ui.BG_INPUT, anchor="w", cursor="hand2")
            lbl.pack(side="left", fill="x", expand=True)
            open_lbl = tk.Label(row, text="查看 ›", font=ui.FONT_SMALL, fg=ui.ACCENT,
                                bg=ui.BG_INPUT, cursor="hand2")
            open_lbl.pack(side="right")

            def _open(_e=None, p=path):
                try:
                    webbrowser.open(f"file:///{p.replace(os.sep, '/')}")
                except Exception:
                    os.startfile(p)

            def _enter(_e, r=row, a=lbl, b=open_lbl):
                r.configure(bg=ui.BG_HOVER)
                a.configure(bg=ui.BG_HOVER)
                b.configure(bg=ui.BG_HOVER)

            def _leave(_e, r=row, a=lbl, b=open_lbl):
                r.configure(bg=ui.BG_INPUT)
                a.configure(bg=ui.BG_INPUT)
                b.configure(bg=ui.BG_INPUT)

            for w in (row, lbl, open_lbl):
                w.bind("<Button-1>", _open)
                w.bind("<Enter>", _enter)
                w.bind("<Leave>", _leave)

    def _browse_report_dir(self):
        d = filedialog.askdirectory(title="选择报告输出目录", parent=self.root)
        if d:
            self.entry_report_dir.set(d.replace("/", "\\"))
            self._refresh_recent_reports()

    def _open_reports_folder(self):
        r_dir = self._resolve_report_dir()
        os.makedirs(r_dir, exist_ok=True)
        os.startfile(r_dir)

    # ==================== Page 6: System & Operations ====================

    def _build_page_system(self, container: tk.Frame):
        scroll = ui.ScrollablePage(container)
        scroll.pack(fill="both", expand=True)
        body = tk.Frame(scroll.inner, bg=ui.BG_CONTENT, padx=28, pady=22)
        body.pack(fill="both", expand=True)

        self._make_page_header(body, "系统与运维", "管理开机自启、Windows 快捷方式、运行日志与卸载清理")

        # Card 1: System Integration
        c_sys = ui.Card(body, title="Windows 系统集成")
        c_sys.pack(fill="x", pady=(0, 14))

        # Autostart
        self.var_autostart = tk.BooleanVar(value=False)
        r_auto = ui.SettingRow(c_sys.body, "开机自动启动", "随 Windows 登录静默运行托盘与后台监控")
        r_auto.pack(fill="x")
        self.lbl_autostart_status = r_auto.desc_label
        ui.ToggleSwitch(r_auto.right, self.var_autostart, command=self._toggle_autostart, scale=self.scale).pack()

        # Desktop shortcut
        r_desk = ui.SettingRow(c_sys.body, "桌面快捷方式", "检测中…", divider=True)
        r_desk.pack(fill="x", pady=(12, 0))
        self.lbl_desktop_status = r_desk.desc_label
        ui.FlatButton(r_desk.right, "移除", command=self._remove_desktop_icon,
                      variant="surface_ghost", font=ui.FONT_SMALL, padx=10, pady=4).pack(side="right", padx=(6, 0))
        ui.FlatButton(r_desk.right, "创建", command=self._create_desktop_icon,
                      variant="secondary", font=ui.FONT_SMALL_BOLD, padx=10, pady=4).pack(side="right")

        # Start menu + AUMID
        r_menu = ui.SettingRow(c_sys.body, "开始菜单与通知标识", "检测中…", divider=True)
        r_menu.pack(fill="x", pady=(12, 0))
        self.lbl_startmenu_status = r_menu.desc_label
        ui.FlatButton(r_menu.right, "移除", command=self._remove_startmenu_icon,
                      variant="surface_ghost", font=ui.FONT_SMALL, padx=10, pady=4).pack(side="right", padx=(6, 0))
        ui.FlatButton(r_menu.right, "注册", command=self._create_startmenu_icon,
                      variant="secondary", font=ui.FONT_SMALL_BOLD, padx=10, pady=4).pack(side="right")

        # TortoiseSVN Hook
        r_hook = ui.SettingRow(c_sys.body, "TortoiseSVN 提交后 Hook", "检测中…", divider=True)
        r_hook.pack(fill="x", pady=(12, 0))
        self.lbl_hook_status = r_hook.desc_label
        ui.FlatButton(r_hook.right, "卸载", command=self._uninstall_hook,
                      variant="surface_ghost", font=ui.FONT_SMALL, padx=10, pady=4).pack(side="right", padx=(6, 0))
        ui.FlatButton(r_hook.right, "安装", command=self._install_hook,
                      variant="secondary", font=ui.FONT_SMALL_BOLD, padx=10, pady=4).pack(side="right")

        # Card 2: Runtime Log & Diagnostics
        c_log = ui.Card(body, title="运行日志", subtitle="svn_monitor.log 最近 150 行记录")
        c_log.pack(fill="x", pady=(0, 14))

        ui.FlatButton(c_log.header, "打开文件", command=self._open_log_file,
                      variant="surface_ghost", font=ui.FONT_SMALL, padx=10, pady=4).pack(side="right", padx=(6, 0))
        ui.FlatButton(c_log.header, "刷新", command=self._load_log_tail,
                      variant="secondary", font=ui.FONT_SMALL, padx=10, pady=4).pack(side="right", padx=(6, 0))
        ui.FlatButton(c_log.header, "安装自检", command=self._run_diagnostics,
                      variant="accent_subtle", font=ui.FONT_SMALL_BOLD, padx=10, pady=4).pack(side="right")

        log_border = tk.Frame(c_log.body, bg=ui.BORDER_SUBTLE)
        log_border.pack(fill="both", expand=True)
        log_inner = tk.Frame(log_border, bg=ui.BG_CODE)
        log_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.text_log = tk.Text(
            log_inner, bg=ui.BG_CODE, fg=ui.TEXT_SECONDARY,
            font=ui.FONT_MONO_SMALL, height=10, wrap="word",
            relief="flat", bd=0, padx=10, pady=8,
        )
        sb = ttk.Scrollbar(log_inner, orient="vertical", command=self.text_log.yview,
                           style="Dark.Vertical.TScrollbar")
        self.text_log.configure(yscrollcommand=sb.set)
        self.text_log.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y", padx=2, pady=2)

        # Card 3: Danger Zone
        c_danger = ui.Card(
            body, title="彻底卸载与清理",
            subtitle="终止守护进程并清除注册表项（AUMID、URI 协议、TortoiseSVN Hook）及全部快捷方式",
            danger=True,
        )
        c_danger.pack(fill="x", pady=(0, 10))

        self.var_clean_reports = tk.BooleanVar(value=False)
        self.var_clean_logs = tk.BooleanVar(value=True)

        opts = tk.Frame(c_danger.body, bg=ui.DANGER_SOFT)
        opts.pack(fill="x", pady=(0, 12))

        r_cr = ui.SettingRow(opts, "清空历史 HTML 报告", "", bg=ui.DANGER_SOFT)
        r_cr.pack(fill="x", pady=(0, 8))
        ui.ToggleSwitch(r_cr.right, self.var_clean_reports, scale=self.scale, bg=ui.DANGER_SOFT).pack()

        r_cl = ui.SettingRow(opts, "清理运行日志与状态缓存", "", bg=ui.DANGER_SOFT)
        r_cl.pack(fill="x")
        ui.ToggleSwitch(r_cl.right, self.var_clean_logs, scale=self.scale, bg=ui.DANGER_SOFT).pack()

        ui.FlatButton(
            c_danger.body, "执行彻底卸载", command=self._on_nuclear_uninstall,
            variant="danger", font=ui.FONT_BODY_BOLD, padx=16, pady=6,
        ).pack(anchor="w")

    def _update_system_integration_labels(self, status: dict):
        self.var_autostart.set(bool(status["autostart"]))
        self.lbl_autostart_status.configure(
            text="● 已开启 · 开机静默守护" if status["autostart"] else "未开启",
            fg=ui.SUCCESS if status["autostart"] else ui.TEXT_MUTED,
        )
        self.lbl_desktop_status.configure(
            text="● 桌面快捷方式已创建" if status["desktop_shortcut"] else "未创建桌面快捷方式",
            fg=ui.SUCCESS if status["desktop_shortcut"] else ui.TEXT_MUTED,
        )
        self.lbl_startmenu_status.configure(
            text="● 已注册开始菜单与通知标识" if status["start_menu_shortcut"] else "未注册开始菜单项",
            fg=ui.SUCCESS if status["start_menu_shortcut"] else ui.TEXT_MUTED,
        )
        self.lbl_hook_status.configure(
            text="● TortoiseSVN 提交后 Hook 已注册" if status["tortoisesvn_hook"] else "未注册客户端 Hook（仅轮询发现）",
            fg=ui.SUCCESS if status["tortoisesvn_hook"] else ui.TEXT_MUTED,
        )

    def _toggle_autostart(self):
        if self.var_autostart.get():
            system_manager.enable_autostart()
            self.toast.show("已开启 Windows 开机自启", tone="success")
        else:
            system_manager.disable_autostart()
            self.toast.show("已关闭 Windows 开机自启", tone="info")
        self._refresh_service_status()

    def _create_desktop_icon(self):
        if system_manager.create_desktop_shortcut():
            self.toast.show("桌面快捷方式已创建", tone="success")
        else:
            self.toast.show("创建桌面快捷方式失败", tone="error")
        self._refresh_service_status()

    def _remove_desktop_icon(self):
        system_manager.remove_desktop_shortcut()
        self.toast.show("已移除桌面快捷方式", tone="info")
        self._refresh_service_status()

    def _create_startmenu_icon(self):
        system_manager.create_start_menu_shortcut()
        system_manager.register_aumid()
        self.toast.show("已注册开始菜单快捷方式与 Windows 通知标识", tone="success")
        self._refresh_service_status()

    def _remove_startmenu_icon(self):
        system_manager.remove_start_menu_shortcut()
        self.toast.show("已移除开始菜单快捷方式", tone="info")
        self._refresh_service_status()

    def _install_hook(self):
        if system_manager.install_tortoisesvn_hook():
            self.toast.show("TortoiseSVN 提交后 Hook 已安装", tone="success")
        else:
            self.toast.show("安装 Hook 失败，请检查权限或现有全局 Hook", tone="error")
        self._refresh_service_status()

    def _uninstall_hook(self):
        system_manager.uninstall_tortoisesvn_hook()
        self.toast.show("已卸载 TortoiseSVN Hook", tone="info")
        self._refresh_service_status()

    def _load_log_tail(self):
        if not hasattr(self, "text_log"):
            return
        if os.path.exists(LOG_PATH):
            try:
                with open(LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
                    tail = "".join(f.readlines()[-150:])
                self.text_log.configure(state="normal")
                self.text_log.delete("1.0", tk.END)
                self.text_log.insert("1.0", tail)
                self.text_log.see(tk.END)
                self.text_log.configure(state="disabled")
            except Exception:
                pass

    def _open_log_file(self):
        if os.path.exists(LOG_PATH):
            os.startfile(LOG_PATH)

    def _run_diagnostics(self):
        py_exe = os.path.join(os.path.dirname(sys.executable), "python.exe")
        if not os.path.isfile(py_exe):
            py_exe = sys.executable
        subprocess.Popen(
            [py_exe, "-B", "-X", "utf8", os.path.join(BASE_DIR, "diagnostics.py"), "--open-report"],
            cwd=BASE_DIR,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )
        self.toast.show("正在运行安装自检，完成后将自动打开报告", tone="info")

    def _on_nuclear_uninstall(self):
        msg = (
            "确定要彻底卸载 SVN Risk Guard 吗？\n\n"
            "• 强制终止后台守护与托盘进程\n"
            "• 清除 AUMID、URI 协议、开机自启与 TortoiseSVN Hook\n"
            "• 删除桌面与开始菜单快捷方式"
        )
        if not messagebox.askyesno("彻底卸载确认", msg, icon="warning", parent=self.root):
            return
        system_manager.nuclear_uninstall(
            clean_reports=bool(self.var_clean_reports.get()),
            clean_logs=bool(self.var_clean_logs.get()),
        )
        messagebox.showinfo("卸载完成", "SVN Risk Guard 已彻底清理完毕。", parent=self.root)
        self.root.destroy()
        sys.exit(0)

    # ==================== Quick Manual Audit Dialog ====================

    def _open_manual_audit_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title("主动代码审查")
        dlg.configure(bg=ui.BG_CONTENT)
        dlg.resizable(False, False)
        dlg.transient(self.root)
        dlg.grab_set()

        wrap = tk.Frame(dlg, bg=ui.BG_CONTENT, padx=22, pady=18)
        wrap.pack(fill="both", expand=True)

        tk.Label(wrap, text="主动代码审查", font=ui.FONT_SECTION,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_CONTENT).pack(anchor="w")
        tk.Label(wrap, text="选择本地 SVN 项目目录及审查模式，立即触发 AI 分析",
                 font=ui.FONT_SMALL, fg=ui.TEXT_SECONDARY, bg=ui.BG_CONTENT).pack(anchor="w", pady=(3, 14))

        # Load known repos from repo_states.json
        known = []
        state_file = os.path.join(BASE_DIR, "repo_states.json")
        if os.path.exists(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f:
                    known = [p for p in sorted(json.load(f).keys()) if os.path.isdir(p)]
            except Exception:
                pass

        tk.Label(wrap, text="目标项目目录", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_CONTENT).pack(anchor="w", pady=(0, 5))
        dir_row = tk.Frame(wrap, bg=ui.BG_CONTENT)
        dir_row.pack(fill="x", pady=(0, 14))

        repo_var = tk.StringVar(value=known[0] if known else "")
        combo_repo = ttk.Combobox(dir_row, textvariable=repo_var, values=known,
                                  font=ui.FONT_BODY, style="Dark.TCombobox")
        combo_repo.pack(side="left", fill="x", expand=True, padx=(0, 8))

        def pick_dir():
            d = filedialog.askdirectory(title="选择要审查的项目目录", parent=dlg)
            if d:
                repo_var.set(d.replace("/", "\\"))

        ui.FlatButton(dir_row, "浏览", command=pick_dir, variant="secondary",
                      font=ui.FONT_SMALL, padx=10, pady=6).pack(side="right")

        tk.Label(wrap, text="审查模式", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_CONTENT).pack(anchor="w", pady=(0, 6))
        mode_var = tk.StringVar(value="full_ad")
        ui.SegmentedControl(
            wrap,
            [("full_ad", "全项目广告专项审计"), ("diff", "最新本地改动审查")],
            mode_var,
        ).pack(fill="x", pady=(0, 18))

        actions = tk.Frame(wrap, bg=ui.BG_CONTENT)
        actions.pack(fill="x")

        def launch():
            target = repo_var.get().strip()
            if not target or not os.path.isdir(target):
                self.toast.show("请选择有效的本地项目目录", tone="warning")
                return
            self._save_config(show_feedback=False)
            from manual_checker import ManualChecker
            ManualChecker().run_check_async(target, audit_mode=mode_var.get())
            self.toast.show(f"已启动审查：{os.path.basename(target.rstrip(os.sep))}", tone="info")
            dlg.destroy()

        ui.FlatButton(actions, "开始审查", command=launch, variant="primary",
                      font=ui.FONT_BODY_BOLD, padx=16, pady=6).pack(side="right", padx=(8, 0))
        ui.FlatButton(actions, "取消", command=dlg.destroy, variant="secondary",
                      font=ui.FONT_BODY, padx=14, pady=6).pack(side="right")

        dlg.bind("<Escape>", lambda _: dlg.destroy())
        w = ui.px(480, self.scale)
        h = ui.px(250, self.scale)
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        y = self.root.winfo_rooty() + max(0, (self.root.winfo_height() - h) // 2)
        dlg.geometry(f"{w}x{h}+{x}+{y}")
        ui.apply_window_chrome(dlg, caption_color=ui.BG_CONTENT)
        dlg.deiconify()


# ==================== Single-Instance Lifecycle ====================

@contextmanager
def claim_control_center():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.ReleaseMutex.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)

    handle = kernel32.CreateMutexW(None, True, WINDOW_MUTEX)
    created = ctypes.get_last_error() != 183
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())

    owned = created
    try:
        if not created:
            result = kernel32.WaitForSingleObject(handle, 0)
            if result == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
            owned = result in (0, 0x80)
        yield owned
    finally:
        if owned:
            kernel32.ReleaseMutex(handle)
        kernel32.CloseHandle(handle)


def activate_control_center():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.FindWindowW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR)
    user32.FindWindowW.restype = wintypes.HWND
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.IsIconic.argtypes = (wintypes.HWND,)
    user32.ShowWindowAsync.argtypes = (wintypes.HWND, ctypes.c_int)
    user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
    user32.FlashWindow.argtypes = (wintypes.HWND, wintypes.BOOL)

    hwnd = None
    for title in (WINDOW_TITLE, *LEGACY_WINDOW_TITLES):
        hwnd = user32.FindWindowW("TkTopLevel", title)
        if hwnd:
            break
    if hwnd and user32.IsWindowVisible(hwnd):
        if user32.IsIconic(hwnd):
            user32.ShowWindowAsync(hwnd, 9)
        if not user32.SetForegroundWindow(hwnd):
            user32.FlashWindow(hwnd, True)


def show_control_center(root: tk.Tk):
    scale = ui.get_scale(root)
    root.title(WINDOW_TITLE)
    root.configure(bg=ui.BG_APP)
    ui.center_window(root, WINDOW_WIDTH, WINDOW_HEIGHT, scale)
    root.minsize(ui.px(840, scale), ui.px(580, scale))
    app = ControlCenterApp(root)
    app.content.pack(fill="both", expand=True)
    root.update_idletasks()
    ui.apply_window_chrome(root, caption_color=ui.BG_APP)
    root.deiconify()
    root.after(0, app._refresh_service_status)


def main():
    exe_path = os.path.join(BASE_DIR, "SVN Risk Guard.exe")
    wv_loader = os.path.join(BASE_DIR, "webview2", "WebView2Loader.dll")
    if "--tk" not in sys.argv and os.path.isfile(exe_path) and os.path.isfile(wv_loader):
        subprocess.Popen([exe_path, "--ui"], cwd=BASE_DIR)
        return
    with claim_control_center() as owns_window:
        if not owns_window:
            activate_control_center()
            return
        ui.enable_dpi_awareness()
        system_manager.set_taskbar_identity()
        root = tk.Tk()
        root.withdraw()
        system_manager.set_window_icon(root)
        show_control_center(root)
        root.mainloop()


if __name__ == "__main__":
    main()
