"""Aegis Studio Carbon & Emerald HTML risk audit report generator."""
import html
import os
import re
import time

from app_version import VERSION
from risk_evaluator import RiskAssessmentResult
from svn_listener import SVNCommitInfo


def _render_inline_md(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    return escaped


def _render_ai_summary(raw_text: str) -> str:
    """Convert structured LLM audit output (with fenced code blocks) into clean HTML."""
    text = (raw_text or "").strip()
    if not text:
        return '<p class="muted">暂无 AI 审计摘要。</p>'

    blocks = []
    lines = text.splitlines()
    in_code = False
    code_lang = ""
    code_buf = []
    list_buf = []

    def flush_list():
        nonlocal list_buf
        if list_buf:
            items = "".join(f"<li>{_render_inline_md(item)}</li>" for item in list_buf)
            blocks.append(f'<ul class="ai-list">{items}</ul>')
            list_buf = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_list()
            if not in_code:
                in_code = True
                code_lang = html.escape(stripped[3:].strip() or "code")
                code_buf = []
            else:
                in_code = False
                code_html = html.escape("\n".join(code_buf))
                blocks.append(
                    f'<div class="code-block"><div class="code-hd"><span>{code_lang}</span>'
                    f'<button class="copy-btn" onclick="copyCode(this)">复制</button></div>'
                    f"<pre>{code_html}</pre></div>"
                )
                code_buf = []
            continue

        if in_code:
            code_buf.append(line)
            continue

        if not stripped:
            flush_list()
            continue

        if stripped.startswith("[AI Audit") or stripped.startswith("[DeepSeek AI Audit"):
            flush_list()
            blocks.append(f'<div class="model-tag">{html.escape(stripped.rstrip(":"))}</div>')
            continue

        sec_match = re.match(r"^(?:\*\*)?【([^】]+)】\s*[:：]?\s*(.*)$", stripped)
        if sec_match:
            flush_list()
            sec_title = html.escape(sec_match.group(1))
            sec_rest = sec_match.group(2).strip()
            blocks.append(f'<div class="ai-sec-title">{sec_title}</div>')
            if sec_rest:
                blocks.append(f'<p class="ai-p">{_render_inline_md(sec_rest)}</p>')
            continue

        if stripped.startswith("### "):
            flush_list()
            blocks.append(f'<div class="ai-sec-title">{_render_inline_md(stripped[4:])}</div>')
            continue
        if stripped.startswith("## "):
            flush_list()
            blocks.append(f'<div class="ai-sec-title">{_render_inline_md(stripped[3:])}</div>')
            continue

        if re.match(r"^[-*•]\s+", stripped):
            list_buf.append(re.sub(r"^[-*•]\s+", "", stripped))
            continue

        flush_list()
        blocks.append(f'<p class="ai-p">{_render_inline_md(stripped)}</p>')

    flush_list()
    if in_code and code_buf:
        blocks.append(
            f'<div class="code-block"><div class="code-hd"><span>{code_lang}</span>'
            f'<button class="copy-btn" onclick="copyCode(this)">复制</button></div>'
            f'<pre>{html.escape(chr(10).join(code_buf))}</pre></div>'
        )
    return "\n".join(blocks)


class ReportGenerator:
    """Modern Carbon & Emerald HTML risk audit report generator."""

    def __init__(self, output_dir: str = "reports"):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.output_dir = os.path.join(base_dir, output_dir) if not os.path.isabs(output_dir) else output_dir
        os.makedirs(self.output_dir, exist_ok=True)

    def generate_html_report(self, commit_info: SVNCommitInfo, result: RiskAssessmentResult) -> str:
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        repo_name = os.path.basename(commit_info.repo_path.rstrip(r"\/"))
        filename = f"risk_report_{repo_name}_r{commit_info.revision}_{timestamp}.html"
        report_path = os.path.join(self.output_dir, filename)

        commit_date = html.escape(commit_info.date or "未知")
        commit_timestamp = commit_info.timestamp()
        if commit_timestamp is not None:
            commit_date = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(commit_timestamp))

        repo_label = html.escape(repo_name)
        author = html.escape(commit_info.author or "Unknown")
        message = html.escape(commit_info.message or "未填写提交说明")
        rev_label = f"r{commit_info.revision}" if commit_info.revision else "本地主动审查"

        level_styles = {
            "HIGH": ("#FB7185", "rgba(244,63,94,0.14)", "rgba(244,63,94,0.34)", "高风险 · HIGH"),
            "MEDIUM": ("#FBBF24", "rgba(245,158,11,0.14)", "rgba(245,158,11,0.34)", "中风险 · MEDIUM"),
            "LOW": ("#818CF8", "rgba(99,102,241,0.14)", "rgba(99,102,241,0.34)", "低风险 · LOW"),
            "NONE": ("#34D399", "rgba(16,185,129,0.14)", "rgba(16,185,129,0.34)", "无风险 · NONE"),
            "INCOMPLETE": ("#9AA4B5", "rgba(154,164,181,0.12)", "rgba(154,164,181,0.28)", "未完成 · INCOMPLETE"),
        }
        badge_fg, badge_bg, badge_bd, badge_text = level_styles.get(
            result.highest_level, level_styles["NONE"]
        )

        file_pills = []
        for cf in commit_info.changed_files[:40]:
            act = html.escape(str(cf.get("action", "M")))
            p = html.escape(str(cf.get("path", "")))
            file_pills.append(f'<span class="file-chip"><span class="act">{act}</span>{p}</span>')
        if len(commit_info.changed_files) > 40:
            file_pills.append(f'<span class="file-chip muted">+{len(commit_info.changed_files) - 40} 个文件</span>')
        files_html = "".join(file_pills) or '<span class="muted">无具体文件清单</span>'

        diff_rows = []
        for idx, raw_line in enumerate((commit_info.diff_text or "").splitlines(), 1):
            esc = html.escape(raw_line) or " "
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                cls = "diff-add"
            elif raw_line.startswith("-") and not raw_line.startswith("---"):
                cls = "diff-del"
            elif raw_line.startswith("@@") or raw_line.startswith("Index: "):
                cls = "diff-hunk"
            else:
                cls = "diff-ctx"
            diff_rows.append(
                f'<div class="diff-line {cls}"><span class="ln">{idx}</span><span class="code">{esc}</span></div>'
            )
        rendered_diff = (
            "".join(diff_rows)
            if diff_rows
            else '<div class="diff-empty">无文本代码变更（或为全项目源码切片模式）</div>'
        )
        rendered_ai = _render_ai_summary(result.ai_summary or "")

        html_content = f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SVN Risk Guard · {repo_label} ({rev_label})</title>
  <style>
    :root, [data-theme="dark"] {{
      --bg-app: #0B0D11;
      --bg-surface: #161A23;
      --bg-input: #0D1016;
      --bg-code: #090B10;
      --border: rgba(255,255,255,0.08);
      --border-strong: rgba(255,255,255,0.15);
      --text: #F3F5F8;
      --text-sec: #9AA4B5;
      --text-muted: #636E82;
      --accent: #34D399;
      --accent-soft: rgba(16,185,129,0.13);
      --accent-bd: rgba(16,185,129,0.32);
    }}
    [data-theme="light"] {{
      --bg-app: #F6F7FA;
      --bg-surface: #FFFFFF;
      --bg-input: #F4F6FA;
      --bg-code: #F1F3F7;
      --border: #E5E8EF;
      --border-strong: #CDD4E0;
      --text: #111827;
      --text-sec: #525E71;
      --text-muted: #8893A6;
      --accent: #059669;
      --accent-soft: rgba(5,150,105,0.1);
      --accent-bd: rgba(5,150,105,0.3);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      padding: 32px 20px 56px;
      background: var(--bg-app);
      color: var(--text);
      font-family: "Segoe UI Variable Text", "Noto Sans SC", "HarmonyOS Sans SC", "MiSans", "PingFang SC", "Microsoft YaHei UI", -apple-system, sans-serif;
      font-size: 14px;
      line-height: 1.65;
      -webkit-font-smoothing: antialiased;
    }}
    .wrap {{ max-width: 980px; margin: 0 auto; }}
    .topbar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      padding: 22px 26px;
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      margin-bottom: 18px;
    }}
    .brand-row {{ display: flex; align-items: center; gap: 14px; }}
    .title {{ margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.02em; }}
    .sub {{ color: var(--text-sec); font-size: 12.5px; margin-top: 3px; }}
    .top-right {{ display: flex; align-items: center; gap: 10px; }}
    .theme-btn {{
      background: var(--bg-input);
      border: 1px solid var(--border-strong);
      color: var(--text-sec);
      border-radius: 9px;
      padding: 6px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .theme-btn:hover {{ color: var(--text); }}
    .badge {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 700;
      letter-spacing: 0.02em;
      color: {badge_fg};
      background: {badge_bg};
      border: 1px solid {badge_bd};
      white-space: nowrap;
    }}
    .badge::before {{
      content: "";
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: {badge_fg};
    }}
    .card {{
      background: var(--bg-surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px 24px;
      margin-bottom: 18px;
    }}
    .card-hd {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--border);
    }}
    .card-title {{ font-size: 14.5px; font-weight: 700; color: var(--text); }}
    .card-meta {{ font-size: 12px; color: var(--text-muted); }}
    .meta-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }}
    @media (max-width: 680px) {{ .meta-grid {{ grid-template-columns: repeat(2, 1fr); }} }}
    .meta-item {{
      background: var(--bg-input);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 10px 13px;
    }}
    .meta-k {{ font-size: 11.5px; color: var(--text-muted); }}
    .meta-v {{ font-size: 13.5px; font-weight: 600; color: var(--text); margin-top: 2px; font-family: "Cascadia Mono", Consolas, monospace; }}
    .commit-msg {{
      background: var(--bg-input);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 12px 14px;
      color: var(--text-sec);
      font-size: 13px;
      white-space: pre-wrap;
    }}
    .files-wrap {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }}
    .file-chip {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 9px;
      border-radius: 7px;
      background: var(--bg-input);
      border: 1px solid var(--border);
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 12px;
      color: var(--text-sec);
    }}
    .file-chip .act {{ color: var(--accent); font-weight: 700; }}
    .model-tag {{
      display: inline-block;
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 11.5px;
      color: var(--accent);
      background: var(--accent-soft);
      border: 1px solid var(--accent-bd);
      border-radius: 7px;
      padding: 3px 10px;
      margin-bottom: 12px;
    }}
    .ai-sec-title {{ font-size: 13.5px; font-weight: 700; color: var(--accent); margin: 16px 0 6px; }}
    .ai-p {{ margin: 0 0 8px; color: var(--text); }}
    .ai-list {{ margin: 4px 0 10px; padding-left: 20px; color: var(--text-sec); }}
    .ai-list li {{ margin-bottom: 4px; }}
    code {{
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 12.5px;
      background: var(--bg-code);
      border: 1px solid var(--border);
      border-radius: 5px;
      padding: 1px 5px;
      color: var(--accent);
    }}
    .code-block {{
      margin: 10px 0 14px;
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      background: var(--bg-code);
    }}
    .code-hd {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 6px 12px;
      font-size: 11px;
      font-family: "Cascadia Mono", Consolas, monospace;
      color: var(--text-muted);
      border-bottom: 1px solid var(--border);
      text-transform: uppercase;
    }}
    .copy-btn {{
      border: 1px solid var(--border-strong);
      background: transparent;
      color: var(--text-sec);
      border-radius: 6px;
      padding: 2px 8px;
      font-size: 11px;
      cursor: pointer;
    }}
    .copy-btn:hover {{ color: var(--accent); border-color: var(--accent-bd); }}
    .code-block pre {{
      margin: 0;
      padding: 12px 14px;
      overflow-x: auto;
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 12.5px;
      line-height: 1.55;
      color: var(--text);
    }}
    .diff-box {{
      background: var(--bg-code);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow-x: auto;
      font-family: "Cascadia Mono", Consolas, monospace;
      font-size: 12.5px;
      line-height: 1.55;
    }}
    .diff-line {{ display: flex; padding: 0 12px 0 0; white-space: pre; }}
    .diff-line .ln {{
      min-width: 46px;
      padding: 0 10px;
      text-align: right;
      color: var(--text-muted);
      user-select: none;
      border-right: 1px solid var(--border);
      margin-right: 12px;
    }}
    .diff-add {{ background: rgba(16, 185, 129, 0.12); color: #34D399; }}
    .diff-del {{ background: rgba(244, 63, 94, 0.12); color: #FB7185; }}
    .diff-hunk {{ background: rgba(99, 102, 241, 0.12); color: #818CF8; font-weight: 600; }}
    .diff-ctx {{ color: var(--text-sec); }}
    .diff-empty {{ padding: 18px; color: var(--text-muted); }}
    .muted {{ color: var(--text-muted); }}
    .foot {{ text-align: center; font-size: 11.5px; color: var(--text-muted); margin-top: 20px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header class="topbar">
      <div class="brand-row">
        <svg width="38" height="38" viewBox="0 0 256 256" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="s" x1="18%" y1="6%" x2="82%" y2="95%"><stop offset="0%" stop-color="#34D399"/><stop offset="100%" stop-color="#047857"/></linearGradient>
          </defs>
          <rect x="8" y="8" width="240" height="240" rx="58" fill="#11141B" stroke="#10B981" stroke-opacity="0.6" stroke-width="5"/>
          <path d="M128 42 L198 67 C201 68 203 71 203 75 L203 128 C203 173 171 204 128 218 C85 204 53 173 53 128 L53 75 C53 71 55 68 58 67 Z" fill="url(#s)"/>
          <path d="M92 132 L117 157 L168 103" fill="none" stroke="#FFFFFF" stroke-width="20" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div>
          <h1 class="title">{repo_label}</h1>
          <div class="sub">SVN Risk Guard 代码审计报告 · {rev_label} · 生成于 {time.strftime('%Y-%m-%d %H:%M:%S')}</div>
        </div>
      </div>
      <div class="top-right">
        <button class="theme-btn" onclick="toggleTheme()">切换主题</button>
        <div class="badge">{badge_text}</div>
      </div>
    </header>

    <section class="card">
      <div class="card-hd">
        <div class="card-title">提交概览</div>
        <div class="card-meta">{len(commit_info.changed_files)} 个变更文件</div>
      </div>
      <div class="meta-grid">
        <div class="meta-item"><div class="meta-k">提交作者</div><div class="meta-v">{author}</div></div>
        <div class="meta-item"><div class="meta-k">版本号</div><div class="meta-v">{rev_label}</div></div>
        <div class="meta-item"><div class="meta-k">提交时间</div><div class="meta-v">{commit_date}</div></div>
        <div class="meta-item"><div class="meta-k">综合判定</div><div class="meta-v">{result.highest_level}</div></div>
      </div>
      <div class="commit-msg">{message}</div>
      <div class="files-wrap">{files_html}</div>
    </section>

    <section class="card">
      <div class="card-hd">
        <div class="card-title">AI 深度风险推演</div>
        <div class="card-meta">AI Audit Engine</div>
      </div>
      <div class="ai-body">{rendered_ai}</div>
    </section>

    <section class="card">
      <div class="card-hd">
        <div class="card-title">代码变更 Diff</div>
        <div class="card-meta">{len(diff_rows)} 行</div>
      </div>
      <div class="diff-box">{rendered_diff}</div>
    </section>

    <footer class="foot">SVN Risk Guard v{VERSION} · Aegis Studio Audit Report</footer>
  </div>
  <script>
    function toggleTheme() {{
      const root = document.documentElement;
      root.setAttribute("data-theme", root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    }}
    function copyCode(btn) {{
      const pre = btn.closest(".code-block").querySelector("pre");
      navigator.clipboard.writeText(pre.innerText).then(() => {{
        btn.textContent = "已复制";
        setTimeout(() => btn.textContent = "复制", 1500);
      }});
    }}
  </script>
</body>
</html>
"""
        with open(report_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(html_content)

        return report_path
