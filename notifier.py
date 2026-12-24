import base64
import hashlib
import logging
import os
import re
import sys
import urllib.parse
import subprocess
import threading
from pathlib import Path
from html import escape

class WindowsNotifier:
    """Windows 原生 Toast 通知引擎 (严格绑定 SVN Risk Guard 官方 AUMID 与 svnriskguard:// 交互协议)"""

    APP_ID = "SVN.RiskGuard"

    @staticmethod
    def _sanitize_toast_id(value: str, max_len: int = 64) -> str:
        """Sanitize Windows Toast Tag/Group into a <=64-char ASCII identifier."""
        if not value:
            return ""
        raw = str(value)
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip("-")
        if not cleaned:
            return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]
        if len(cleaned) > max_len:
            digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
            prefix = cleaned[: max_len - len(digest) - 1].rstrip(".-_")
            return f"{prefix}-{digest}" if prefix else digest
        return cleaned

    _desktop = None

    @classmethod
    def _update_card(cls, action, group, project="", body="", working_copy=""):
        # Called serially by the watch loop. Commit text is data, never a command line.
        child = cls._desktop
        try:
            if child is None or child.poll() is not None:
                if action != "show":
                    return False
                exe = Path(__file__).with_name("SVN Risk Guard.exe")
                child = subprocess.Popen([str(exe), "--watch-desktop"], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
                cls._desktop = child
            fields = (action, group, project, body, working_copy) if working_copy else (action, group, project, body)
            packet = b"|".join(base64.b64encode(s.encode("utf8")) for s in fields)
            child.stdin.write(packet + b"\n")
            child.stdin.flush()
            reply = []
            def receive():
                try:
                    reply.append(child.stdout.readline())
                except OSError:
                    pass
            reader = threading.Thread(target=receive, daemon=True)
            reader.start()
            reader.join(4)
            if reply and reply[0].strip() == b"busy":
                return False
            if not reply or reply[0].strip() != b"ok":
                raise OSError("Desktop card not acknowledged")
            return True
        except OSError as error:
            logging.warning("Desktop card unavailable: %s", error)
            cls._desktop = None
            if child and child.stdin:
                try:
                    child.stdin.close()
                except OSError:
                    pass
            return False

    @classmethod
    def clear_watch(cls, key):
        group = cls._sanitize_toast_id("watch-" + key)
        cls._update_card("sync", group)
        script = (
            "$ErrorActionPreference = 'Stop'\n"
            "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
            "ContentType=WindowsRuntime]::History.Remove('latest', "
            f"'{group}', '{cls.APP_ID}')"
        )
        try:
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand",
                            base64.b64encode(script.encode("utf-16-le")).decode("ascii")],
                           capture_output=True, timeout=10, check=True,
                           creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        except (OSError, subprocess.SubprocessError):
            logging.warning("Could not remove watch notification %s", group)

    @classmethod
    def send_toast(cls, title: str, message: str, report_path: str = None, persistent: bool = False,
                   play_sound: bool = True, tag: str = None, group: str = None,
                   suppress_popup: bool = False, working_copy: str = None) -> bool:
        safe_tag = cls._sanitize_toast_id(tag)
        safe_group = cls._sanitize_toast_id(group)
        card_visible = False
        if safe_tag == "latest" and safe_group.startswith("watch-"):
            action = "refresh" if suppress_popup else "show"
            project_name = title.removesuffix("  ·  SVN 有新提交")
            if working_copy:
                handled = cls._update_card(action, safe_group, project_name, message, working_copy)
            else:
                handled = cls._update_card(action, safe_group, project_name, message)
            card_visible = handled and not suppress_popup
            suppress_popup = True
            if action == "show" and not handled:
                # No desktop acknowledgement: keep the candidate for the next poll.
                return False
        try:
            scenario_attr = 'scenario="reminder"' if persistent else ''
            
            if report_path and os.path.exists(report_path):
                escaped_path = urllib.parse.quote(report_path)
                launch_uri = f"svnriskguard://report?path={escaped_path}"
                action_xml = f'<action content="打开审计报告" activationType="protocol" arguments="{launch_uri}"/>'
            else:
                launch_uri = "svnriskguard://controlcenter"
                action_xml = '<action content="打开控制中心" activationType="protocol" arguments="svnriskguard://controlcenter"/>'

            raw_title = title
            title = escape(title)
            message = escape(message)
            audio_xml = "" if play_sound else '<audio silent="true"/>'
            identity_lines = []
            if suppress_popup:
                identity_lines.append("$toast.SuppressPopup = $true")
            if safe_tag:
                identity_lines.append(f"$toast.Tag = '{safe_tag}'")
            if safe_group:
                identity_lines.append(f"$toast.Group = '{safe_group}'")
            identity_ps = "\n".join(identity_lines)

            # A literal here-string preserves the author and project text as data.
            ps_script = f"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] > $null

$template = @'
<toast {scenario_attr} activationType="protocol" launch="{launch_uri}">
    <visual>
        <binding template="ToastGeneric">
            <text>{title}</text>
            <text>{message}</text>
        </binding>
    </visual>
    <actions>
        {action_xml}
    </actions>
    {audio_xml}
</toast>
'@

$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml($template)
$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
{identity_ps}
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("{cls.APP_ID}").Show($toast)
"""
            token = base64.b64encode(ps_script.encode("utf-16-le")).decode("ascii")
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", token],
                capture_output=True,
                check=True,
                timeout=15,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            logging.info(
                "Sent Windows toast (tag=%s, group=%s, persistent=%s, title=%s, report=%s)",
                safe_tag or "-",
                safe_group or "-",
                persistent,
                raw_title,
                report_path or "-",
            )
            return True
        except Exception as e:
            logging.warning(
                "Failed to send Windows toast (%s, tag=%s, group=%s)",
                type(e).__name__,
                safe_tag or "-",
                safe_group or "-",
            )
            return card_visible
