"""Commit Watch subscription panel unified with the Obsidian Slate UI kit."""
import json
import threading
import tkinter as tk
from queue import Empty, SimpleQueue
from tkinter import filedialog
from uuid import uuid4

import ui_theme as ui
from commit_watch import BASE, authors, card_key, history, label, valid_url
from svn_listener import SVNListener


class WatchPanel:
    def __init__(self, app, container: tk.Frame):
        self.app = app
        self.container = container
        self.scale = app.scale
        self.rules = [dict(r) for r in app.config.get("commit_watches", [])]
        self.index = None
        self.results = SimpleQueue()
        self.busy = False

        self.mode = tk.StringVar(value="include")
        self.names = tk.StringVar()
        self.enabled = tk.BooleanVar(value=True)
        self.names.trace_add("write", self.change)

        page = tk.Frame(container, bg=ui.BG_CONTENT, padx=28, pady=22)
        page.pack(fill="both", expand=True)

        # Page header
        app._make_page_header(
            page,
            "提交提醒",
            "只读监听远端 SVN 提交，按本地工作副本版本自动识别尚未拉取的提交",
        )

        # Master-detail split
        body = tk.Frame(page, bg=ui.BG_CONTENT)
        body.pack(fill="both", expand=True)

        # Left column: watched repository list
        left_card = ui.Card(body, pad=12)
        left_w = ui.px(220, self.scale)
        left_card.configure(width=left_w)
        left_card.pack(side="left", fill="y", padx=(0, 14))
        left_card.pack_propagate(False)

        ui.FlatButton(
            left_card.body, "+ 选择工作副本", command=self.folder,
            variant="primary", font=ui.FONT_BODY_BOLD, padx=10, pady=6, fill_width=True,
        ).pack(fill="x")
        ui.FlatButton(
            left_card.body, "粘贴 SVN 地址", command=self.address,
            variant="secondary", font=ui.FONT_SMALL, padx=10, pady=5, fill_width=True,
        ).pack(fill="x", pady=(6, 10))

        list_wrap = tk.Frame(left_card.body, bg=ui.BORDER_SUBTLE)
        list_wrap.pack(fill="both", expand=True, pady=(0, 10))
        list_inner = tk.Frame(list_wrap, bg=ui.BG_INPUT)
        list_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.listing = tk.Listbox(
            list_inner,
            bg=ui.BG_INPUT,
            fg=ui.TEXT_PRIMARY,
            font=ui.FONT_BODY,
            relief="flat",
            bd=0,
            highlightthickness=0,
            exportselection=False,
            selectbackground=ui.ACCENT_SOFT,
            selectforeground=ui.ACCENT,
            activestyle="none",
        )
        self.listing.pack(fill="both", expand=True, padx=6, pady=4)
        self.listing.bind("<<ListboxSelect>>", self.select)

        self.remove_btn = ui.FlatButton(
            left_card.body, "移除所选仓库", command=self.remove,
            variant="danger_subtle", font=ui.FONT_SMALL, padx=10, pady=5, fill_width=True,
        )
        self.remove_btn.pack(fill="x", side="bottom")

        # Right column: empty state or rule editor
        self.right_card = ui.Card(body, pad=18)
        self.right_card.pack(side="left", fill="both", expand=True)
        right = self.right_card.body

        # Empty state
        self.empty = tk.Frame(right, bg=ui.BG_SURFACE)
        tk.Label(self.empty, text="添加第一个关注的仓库", font=ui.FONT_SECTION,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(pady=(90, 6))
        tk.Label(
            self.empty,
            text="从左侧选择本地工作副本或粘贴远端 SVN 地址。\n每个仓库可独立配置关注人员与启停状态。",
            font=ui.FONT_SMALL, fg=ui.TEXT_SECONDARY, bg=ui.BG_SURFACE, justify="center",
        ).pack()

        # Editor state
        self.editor = tk.Frame(right, bg=ui.BG_SURFACE)

        top = tk.Frame(self.editor, bg=ui.BG_SURFACE)
        top.pack(fill="x", pady=(0, 10))
        self.title = tk.Label(top, text="", font=ui.FONT_SECTION,
                              fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE, anchor="w")
        self.title.pack(side="left", fill="x", expand=True)

        toggle_box = tk.Frame(top, bg=ui.BG_SURFACE)
        toggle_box.pack(side="right")
        tk.Label(toggle_box, text="启用提醒", font=ui.FONT_SMALL,
                 fg=ui.TEXT_SECONDARY, bg=ui.BG_SURFACE).pack(side="left", padx=(0, 8))
        ui.ToggleSwitch(toggle_box, self.enabled, command=self.change, scale=self.scale).pack(side="left")

        self.url_entry = ui.StyledEntry(self.editor, mono=True, readonly=True)
        self.url_entry.pack(fill="x", pady=(0, 6))

        self.local_label = tk.Label(self.editor, text="", font=ui.FONT_SMALL,
                                    fg=ui.ACCENT, bg=ui.BG_SURFACE, anchor="w")
        self.local_label.pack(fill="x", pady=(0, 14))

        tk.Label(self.editor, text="匹配策略", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
        ui.SegmentedControl(
            self.editor,
            [("include", "只提醒这些人"), ("exclude", "排除这些人")],
            self.mode,
            command=self.change,
        ).pack(fill="x", pady=(0, 14))

        tk.Label(self.editor, text="提交者用户名（逗号分隔，忽略大小写）", font=ui.FONT_BODY_BOLD,
                 fg=ui.TEXT_PRIMARY, bg=ui.BG_SURFACE).pack(anchor="w", pady=(0, 6))
        self.entry = ui.StyledEntry(self.editor, textvariable=self.names, mono=True)
        self.entry.pack(fill="x", pady=(0, 6))

        self.summary = tk.Label(self.editor, text="", font=ui.FONT_SMALL,
                                fg=ui.ACCENT, bg=ui.BG_SURFACE, anchor="w")
        self.summary.pack(fill="x", pady=(0, 12))

        rec_row = tk.Frame(self.editor, bg=ui.BG_SURFACE)
        rec_row.pack(fill="x", pady=(0, 8))
        tk.Label(rec_row, text="近期提交者快捷点选", font=ui.FONT_SMALL_BOLD,
                 fg=ui.TEXT_SECONDARY, bg=ui.BG_SURFACE).pack(side="left")
        self.btn_recent = ui.FlatButton(
            rec_row, "读取近期提交者", command=self.recent,
            variant="accent_subtle", font=ui.FONT_SMALL_BOLD, padx=10, pady=3,
        )
        self.btn_recent.pack(side="right")

        self.people = tk.Frame(self.editor, bg=ui.BG_SURFACE)
        self.people.pack(fill="x")

        # Bottom sync status bar
        self.hint = tk.Label(page, text="", font=ui.FONT_SMALL,
                             fg=ui.TEXT_SECONDARY, bg=ui.BG_CONTENT, anchor="w")
        self.hint.pack(fill="x", pady=(10, 0))

        self.refresh(0)
        container.after(150, self.receive)

    def caption(self, rule: dict) -> str:
        prefix = "●  " if rule["enabled"] else "○  "
        return prefix + label(rule["url"])

    def refresh(self, index: int):
        self.listing.delete(0, tk.END)
        for rule in self.rules:
            self.listing.insert(tk.END, self.caption(rule))
        self.remove_btn.set_state("normal" if self.rules else "disabled")
        self.empty.pack_forget()
        self.editor.pack_forget()
        if self.rules:
            idx = max(0, min(index, len(self.rules) - 1))
            self.editor.pack(fill="both", expand=True)
            self.listing.selection_set(idx)
            self.listing.see(idx)
            self.select()
        else:
            self.index = None
            self.empty.pack(fill="both", expand=True)
            self.hint.configure(text="可直接粘贴项目或分支 SVN 地址，无需本地检出。", fg=ui.TEXT_MUTED)

    def select(self, _=None):
        if not self.listing.curselection():
            return
        i = self.listing.curselection()[0]
        r = self.rules[i]
        self.index = None
        self.title.configure(text=label(r["url"])[:30])
        self.url_entry.set(r["url"])
        self.mode.set(r["mode"])
        self.names.set(", ".join(r["authors"]))
        self.enabled.set(bool(r["enabled"]))
        self.index = i
        self.clear_people()
        self.change()

        try:
            state = json.loads((BASE / "watch_states.json").read_text("utf-8")).get(r["id"], {})
        except (OSError, ValueError):
            state = {}

        path = r.get("path") or state.get("path")
        if path:
            shown_path = path if len(path) <= 46 else "…" + path[-45:]
            self.local_label.configure(text=f"绑定工作副本  ·  {shown_path}", fg=ui.ACCENT)
        else:
            self.local_label.configure(text="仅远端地址  ·  可用左侧「选择工作副本」绑定本地目录", fg=ui.TEXT_MUTED)

        hint = "保存后将按轮询间隔检查远端新提交。"
        hint_color = ui.TEXT_SECONDARY
        if state.get("error"):
            hint = "上次连接失败，将自动重试。请检查仓库地址和 SVN 登录状态。"
            hint_color = ui.WARNING
        elif path and "local" in state and "revision" in state:
            if state["local"] >= state["revision"]:
                hint = f"已同步  ·  本地 r{state['revision']}  /  远端 r{state['revision']}"
                hint_color = ui.SUCCESS
            else:
                hint = f"有未拉取  ·  本地 r{state['local']}  /  远端 r{state['revision']}"
                hint_color = ui.WARNING
        elif path and "revision" in state:
            hint = "未能核对工作副本版本，暂按时间窗口合并提醒。"
            hint_color = ui.WARNING
        elif "revision" in state:
            hint = f"上次检查至 r{state['revision']}  ·  遵循「通知与报告」中的桌面提醒设置"
        if not self.app.config.get("notifications", {}).get("toast_enabled", True):
            hint = "桌面通知当前已关闭，请在「通知与报告」中重新开启。"
            hint_color = ui.WARNING
        self.hint.configure(text=hint, fg=hint_color)

    def change(self, *_):
        i = self.index
        if i is None:
            return
        r = self.rules[i]
        names = authors(self.names.get())
        selected = {n.casefold() for n in names}

        for chip in self.people.winfo_children():
            name = getattr(chip, "_author_name", "")
            if name.casefold() in selected:
                chip.set_variant("accent_subtle")
            else:
                chip.set_variant("secondary")

        if bool(r["enabled"]) != bool(self.enabled.get()):
            r["id"] = uuid4().hex
        r.update(enabled=bool(self.enabled.get()), mode=self.mode.get(), authors=names)

        cap = self.caption(r)
        if self.listing.get(i) != cap:
            self.listing.delete(i)
            self.listing.insert(i, cap)
            self.listing.selection_set(i)
            self.listing.see(i)

        if not r["enabled"]:
            self.summary.configure(text="已暂停提醒，保存配置后生效", fg=ui.TEXT_MUTED)
        elif names:
            desc = "仅提醒名单中的" if r["mode"] == "include" else "提醒其他提交者，排除名单中的"
            self.summary.configure(text=f"{desc} {len(names)} 位成员", fg=ui.ACCENT)
        else:
            self.summary.configure(text="请输入用户名，或点击右侧读取近期提交者", fg=ui.WARNING)

    def folder(self):
        path = filedialog.askdirectory(title="选择 SVN 工作副本或子目录", parent=self.app.root)
        if path:
            def lookup(client):
                url = client._run_svn_cmd(["info", "--show-item", "url", "."], path)
                return (url, path.replace("/", "\\")) if url else None
            self.run(lookup, None)

    def address(self):
        url = ui.ask_dark_string(
            self.app.root,
            "添加 SVN 监听地址",
            "输入 SVN 项目或分支地址（请勿包含明文密码）",
            mono=True,
        )
        if url:
            self.add(url)

    def add(self, url: str, path: str = None):
        url = url.strip().rstrip("/")
        if not valid_url(url):
            self.hint.configure(text="请输入有效的 SVN 地址，如 https://server/svn/project/trunk", fg=ui.WARNING)
            return
        for i, r in enumerate(self.rules):
            if card_key(r["url"]) == card_key(url):
                if path and path != r.get("path"):
                    r.update(url=url, path=path, id=uuid4().hex)
                self.refresh(i)
                return
        self.rules.append(
            dict(url=url, path=path, enabled=True, mode="include", authors=[], id=uuid4().hex)
        )
        self.refresh(len(self.rules) - 1)
        self.entry.focus_set()
        self.recent()

    def remove(self):
        if self.index is not None:
            self.rules.pop(self.index)
            self.refresh(max(0, self.index - 1))

    def clear_people(self):
        for widget in self.people.winfo_children():
            widget.destroy()

    def recent(self):
        if self.index is None:
            return
        url = self.rules[self.index]["url"]
        self.run(lambda client: history(client, url, limit=100), url)

    def run(self, task, url):
        if self.busy:
            self.hint.configure(text="正在读取 SVN 信息，请稍候…", fg=ui.ACCENT)
            return
        self.busy = True
        self.hint.configure(text="正在连接 SVN 读取记录…", fg=ui.ACCENT)

        def read():
            try:
                result = task(SVNListener(self.app.config))
            except Exception:
                result = None
            self.results.put((url, result))

        threading.Thread(target=read, daemon=True).start()

    def receive(self):
        self.container.after(180, self.receive)
        try:
            url, result = self.results.get_nowait()
        except Empty:
            return
        self.busy = False
        if url and (self.index is None or self.rules[self.index]["url"] != url):
            return
        if result is None:
            self.hint.configure(text="读取失败，请检查 SVN 地址与本机凭据，也可直接手动输入用户名。", fg=ui.WARNING)
        elif url is None:
            self.add(*result)
        else:
            self.clear_people()
            names = list(dict.fromkeys(a for _, a, _ in result if a))
            self.hint.configure(
                text="点击下方姓名加入或移出名单（最多展示最近 6 位）" if names else "暂无历史提交者，请手动输入。",
                fg=ui.TEXT_SECONDARY,
            )
            for col in range(3):
                self.people.columnconfigure(col, weight=1)
            for idx, name in enumerate(names[:6]):
                chip = ui.FlatButton(
                    self.people, name, command=lambda n=name: self.toggle(n),
                    variant="secondary", font=ui.FONT_SMALL, padx=8, pady=5, fill_width=True,
                )
                chip._author_name = name
                chip.grid(row=idx // 3, column=idx % 3, sticky="ew", padx=3, pady=3)
            self.change()

    def toggle(self, name: str):
        names = authors(self.names.get())
        remaining = [n for n in names if n.casefold() != name.casefold()]
        self.names.set(", ".join(remaining if remaining != names else names + [name]))

    def collect(self) -> bool:
        for i, r in enumerate(self.rules):
            if r["enabled"] and not r["authors"]:
                self.app.select_page("watch")
                self.refresh(i)
                self.entry.focus_set()
                self.app.toast.show("请至少指定一位提交者，或关闭该仓库的启用开关", tone="warning", duration_ms=5000)
                return False
        self.app.config["commit_watches"] = [dict(r) for r in self.rules]
        return True
