import os
import sys
import time
import json
import ctypes
import winreg
import subprocess
from typing import Dict, Any, Tuple, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ID = "SVN.RiskGuard"
APP_DISPLAY_NAME = "SVN Risk Guard"
EXE_PATH = os.path.join(BASE_DIR, "SVN Risk Guard.exe")
VBS_PATH = os.path.join(BASE_DIR, "start_silent.vbs")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
PID_FILE = os.path.join(BASE_DIR, "svn_monitor.pid")
LOG_FILE = os.path.join(BASE_DIR, "svn_monitor.log")
RULES_FILE = os.path.join(BASE_DIR, "ai_rules.md")

CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

# ----------------- 快捷方式与 Shell 属性工具 -----------------

def _get_shell():
    import win32com.client
    return win32com.client.Dispatch("WScript.Shell")

def _set_shortcut_aumid(lnk_path: str):
    """设置 Windows 快捷方式的 System.AppUserModel.ID 属性"""
    try:
        from win32com.propsys import propsys, pscon
        store = propsys.SHGetPropertyStoreFromParsingName(lnk_path, None, 2, propsys.IID_IPropertyStore)
        store.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(APP_ID))
        store.Commit()
        return True
    except Exception as e:
        print(f"[WARN] Failed to set AUMID on shortcut {lnk_path}: {e}")
        return False

# ----------------- 1. 桌面快捷方式管理 -----------------

def get_desktop_shortcut_path() -> str:
    # CSIDL_DESKTOPDIRECTORY also resolves redirected user desktops.
    path = ctypes.create_unicode_buffer(260)
    get_folder = ctypes.windll.shell32.SHGetFolderPathW
    get_folder.argtypes = (ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p)
    get_folder.restype = ctypes.c_long
    if get_folder(None, 0x0010, None, 0, path) == 0:
        desktop = path.value
    else:
        desktop = os.path.expandvars(r"%USERPROFILE%\Desktop")
    return os.path.join(desktop, f"{APP_DISPLAY_NAME}.lnk")


def is_desktop_shortcut_installed() -> bool:
    return os.path.exists(get_desktop_shortcut_path())

ICO_PATH = os.path.join(BASE_DIR, "app_icon.ico")


def set_taskbar_identity():
    set_app_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
    set_app_id.argtypes = (ctypes.c_wchar_p,)
    set_app_id.restype = ctypes.c_long
    set_app_id(APP_ID)


def set_window_icon(root):
    root.iconbitmap(ICO_PATH)


def create_desktop_shortcut() -> bool:
    try:
        lnk_path = get_desktop_shortcut_path()
        shell = _get_shell()
        sc = shell.CreateShortcut(lnk_path)
        sc.TargetPath = EXE_PATH
        sc.WorkingDirectory = BASE_DIR
        sc.IconLocation = f"{ICO_PATH},0"
        sc.Description = f"{APP_DISPLAY_NAME} - 实时 SVN 代码风险监控与 AI 审计"
        sc.Save()
        return _set_shortcut_aumid(lnk_path)
    except Exception as e:
        print(f"[ERROR] Create desktop shortcut failed: {e}")
        return False

def remove_desktop_shortcut() -> bool:
    try:
        lnk_path = get_desktop_shortcut_path()
        if os.path.exists(lnk_path):
            os.remove(lnk_path)
        return True
    except Exception as e:
        print(f"[ERROR] Remove desktop shortcut failed: {e}")
        return False

# ----------------- 2. 开始菜单快捷方式管理 -----------------

def get_start_menu_shortcut_path() -> str:
    prog_dir = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs")
    return os.path.join(prog_dir, f"{APP_DISPLAY_NAME}.lnk")

def is_start_menu_shortcut_installed() -> bool:
    return os.path.exists(get_start_menu_shortcut_path())

def create_start_menu_shortcut() -> bool:
    try:
        lnk_path = get_start_menu_shortcut_path()
        shell = _get_shell()
        sc = shell.CreateShortcut(lnk_path)
        sc.TargetPath = EXE_PATH
        sc.WorkingDirectory = BASE_DIR
        sc.IconLocation = f"{ICO_PATH},0"
        sc.Description = f"{APP_DISPLAY_NAME} - 实时 SVN 代码风险监控与 AI 审计"
        sc.Save()
        return _set_shortcut_aumid(lnk_path)
    except Exception as e:
        print(f"[ERROR] Create start menu shortcut failed: {e}")
        return False

def remove_start_menu_shortcut() -> bool:
    try:
        lnk_path = get_start_menu_shortcut_path()
        if os.path.exists(lnk_path):
            os.remove(lnk_path)
        return True
    except Exception as e:
        print(f"[ERROR] Remove start menu shortcut failed: {e}")
        return False

# ----------------- 3. 开机自启动管理 -----------------

def get_startup_shortcut_path() -> str:
    startup_dir = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup")
    return os.path.join(startup_dir, f"{APP_DISPLAY_NAME}.lnk")

def is_autostart_enabled() -> bool:
    return os.path.exists(get_startup_shortcut_path())

def enable_autostart() -> bool:
    try:
        # 清理启动项旧残留
        startup_dir = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup")
        if os.path.exists(startup_dir):
            for f in os.listdir(startup_dir):
                if any(k in f for k in ["start_silent", "SVN Risk", "SVNRiskMonitor"]):
                    try:
                        os.remove(os.path.join(startup_dir, f))
                    except Exception:
                        pass
        
        lnk_path = get_startup_shortcut_path()
        shell = _get_shell()
        sc = shell.CreateShortcut(lnk_path)
        sc.TargetPath = EXE_PATH
        sc.Arguments = "--autostart"
        sc.WorkingDirectory = BASE_DIR
        sc.IconLocation = f"{ICO_PATH},0"
        sc.Description = f"{APP_DISPLAY_NAME} - 开机自启动守护服务 (静默启动)"
        sc.Save()
        _set_shortcut_aumid(lnk_path)
        return True
    except Exception as e:
        print(f"[ERROR] Enable autostart failed: {e}")
        return False

def disable_autostart() -> bool:
    try:
        startup_dir = os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup")
        if os.path.exists(startup_dir):
            for f in os.listdir(startup_dir):
                if any(k in f for k in ["start_silent", "SVN Risk", "SVNRiskMonitor", APP_DISPLAY_NAME]):
                    try:
                        os.remove(os.path.join(startup_dir, f))
                    except Exception:
                        pass
        return True
    except Exception as e:
        print(f"[ERROR] Disable autostart failed: {e}")
        return False

# ----------------- 4. AUMID 与 URI 协议注册表管理 -----------------

def is_aumid_registered() -> bool:
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}", 0, winreg.KEY_READ)
        winreg.CloseKey(key)
        return True
    except FileNotFoundError:
        return False
    except Exception:
        return False

def register_aumid() -> bool:
    try:
        # 1. 注册 AUMID
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}")
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_DISPLAY_NAME)
        winreg.SetValueEx(key, "ShowInSettings", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, ICO_PATH)
        winreg.CloseKey(key)

        # 2. 注册 svnriskguard:// 协议 (支持 Toast 点击即时唤起报告/控制中心)
        proto_key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\svnriskguard")
        winreg.SetValueEx(proto_key, "", 0, winreg.REG_SZ, "URL:SVN Risk Guard Protocol")
        winreg.SetValueEx(proto_key, "URL Protocol", 0, winreg.REG_SZ, "")
        
        cmd_key = winreg.CreateKey(proto_key, r"shell\open\command")
        py_exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        handler_script = os.path.join(BASE_DIR, "url_handler.py")
        winreg.SetValueEx(cmd_key, "", 0, winreg.REG_SZ, f'"{py_exe}" "{handler_script}" "%1"')
        winreg.CloseKey(cmd_key)
        winreg.CloseKey(proto_key)
        return True
    except Exception as e:
        print(f"[ERROR] Register AUMID & Protocol failed: {e}")
        return False

def unregister_aumid() -> bool:
    try:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\AppUserModelId\{APP_ID}")
        except FileNotFoundError:
            pass

        try:
            proto_cmd_path = r"Software\Classes\svnriskguard\shell\open\command"
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, proto_cmd_path)
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\svnriskguard\shell\open")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\svnriskguard\shell")
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\svnriskguard")
        except FileNotFoundError:
            pass
        return True
    except Exception as e:
        print(f"[ERROR] Unregister AUMID & Protocol failed: {e}")
        return False

# ----------------- 5. TortoiseSVN Hook 钩子管理 -----------------

TORTOISESVN_KEY = r"Software\TortoiseSVN"
HOOK_TYPE = "post_commit_hook"
HOOK_SCOPE = "*"
LEGACY_HOOK_NAMES = ("PostCommit_SVN_Risk_Guard", "PostCommit_SVN_Risk_Monitor")


def _risk_guard_hook_entry():
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    python_exe = pythonw if os.path.isfile(pythonw) else sys.executable
    main_py = os.path.join(BASE_DIR, "main.py")
    command = f'"{python_exe}" -B -X utf8 "{main_py}" --hook'
    return HOOK_TYPE, HOOK_SCOPE, command, "false", "hide", "ask"


def _read_hooks(registry_key):
    try:
        value, kind = winreg.QueryValueEx(registry_key, "hooks")
    except FileNotFoundError:
        return ""
    if kind != winreg.REG_SZ:
        raise ValueError("TortoiseSVN's hooks value is not REG_SZ")
    return value


def _hook_entries(value):
    lines = value.splitlines()
    index = 0
    while index < len(lines):
        entry = lines[index:index + 5]
        if len(entry) != 5 or not entry[0].endswith("_hook"):
            raise ValueError("Unrecognized TortoiseSVN hook registration")
        index += 5
        if index < len(lines) and lines[index] in ("ask", "enforce"):
            entry.append(lines[index])
            index += 1
        yield entry


def _is_risk_guard_hook(entry, command):
    main_py = os.path.join(BASE_DIR, "main.py")
    return (entry[0] == HOOK_TYPE
            and (entry[2].casefold() == command.casefold()
                 or entry[2].casefold().endswith(f' "{main_py}" --hook'.casefold())))


def with_risk_guard_hook(value, new_entry, install=True):
    updated = []
    for entry in _hook_entries(value):
        if _is_risk_guard_hook(entry, new_entry[2]):
            continue
        if install and tuple(entry[:2]) == new_entry[:2]:
            raise ValueError("A different global post-commit hook is already configured")
        updated.extend(entry)
    if install:
        updated.extend(new_entry)
    return "\n".join(updated) + "\n" if updated else ""


def is_tortoisesvn_hook_installed() -> bool:
    try:
        expected = _risk_guard_hook_entry()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TORTOISESVN_KEY) as key:
            return any(tuple(entry[:2]) == expected[:2]
                       and _is_risk_guard_hook(entry, expected[2])
                       for entry in _hook_entries(_read_hooks(key)))
    except (OSError, ValueError):
        return False


def install_tortoisesvn_hook() -> bool:
    try:
        access = winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, TORTOISESVN_KEY, 0, access) as key:
            value = _read_hooks(key)
            updated = with_risk_guard_hook(value, _risk_guard_hook_entry())
            if updated != value:
                winreg.SetValueEx(key, "hooks", 0, winreg.REG_SZ, updated)
        return True
    except (OSError, ValueError) as error:
        print(f"[ERROR] Install TortoiseSVN hook failed: {error}")
        return False


def uninstall_tortoisesvn_hook() -> bool:
    try:
        access = winreg.KEY_QUERY_VALUE | winreg.KEY_SET_VALUE
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TORTOISESVN_KEY, 0, access) as key:
                value = _read_hooks(key)
                updated = with_risk_guard_hook(value, _risk_guard_hook_entry(), install=False)
                if updated != value:
                    winreg.SetValueEx(key, "hooks", 0, winreg.REG_SZ, updated)
        except FileNotFoundError:
            pass
        for name in LEGACY_HOOK_NAMES:
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, fr"Software\TortoiseSVN\Hooks\{name}")
            except FileNotFoundError:
                pass
        return True
    except (OSError, ValueError) as error:
        print(f"[ERROR] Uninstall TortoiseSVN hook failed: {error}")
        return False


# Win32 Kernel32 API 64位精确原型定义
kernel32 = ctypes.windll.kernel32
kernel32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
kernel32.OpenProcess.restype = ctypes.c_void_p
kernel32.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
kernel32.GetExitCodeProcess.restype = ctypes.c_int
kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
kernel32.CloseHandle.restype = ctypes.c_int
kernel32.OpenMutexW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
kernel32.OpenMutexW.restype = ctypes.c_void_p

def is_pid_alive(pid: int) -> bool:
    """使用 Win32 OpenProcess 零开销精准检测 PID 是否存活 (绝不创建任何子进程/控制台窗口)"""
    if pid <= 0:
        return False
    try:
        # PROCESS_QUERY_LIMITED_INFORMATION = 0x1000, STILL_ACTIVE = 259
        h_proc = kernel32.OpenProcess(0x1000, 0, pid)
        if h_proc:
            exit_code = ctypes.c_ulong()
            if kernel32.GetExitCodeProcess(h_proc, ctypes.byref(exit_code)):
                kernel32.CloseHandle(h_proc)
                return exit_code.value == 259
            kernel32.CloseHandle(h_proc)
    except Exception:
        pass
    
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

def is_tray_app_running() -> bool:
    """检测原生托盘主程序是否运行 (通过 Win32 Mutex 查询，耗时 < 0.01ms，绝不闪烁窗口)"""
    try:
        h_mutex = kernel32.OpenMutexW(0x00100000, 0, "Global\\SVN_Risk_Guard_SingleInstance_Mutex")
        if h_mutex:
            kernel32.CloseHandle(h_mutex)
            return True
        h_mutex_local = kernel32.OpenMutexW(0x00100000, 0, "Local\\SVN_Risk_Guard_SingleInstance_Mutex")
        if h_mutex_local:
            kernel32.CloseHandle(h_mutex_local)
            return True
    except Exception:
        pass
    return False

# ----------------- 6. 后台守护服务运维管理 -----------------

def get_service_status() -> Dict[str, Any]:
    """检测当前守护进程运行状态 (纯内存/API检测，零窗口闪烁)"""
    is_running = False
    active_pid = None

    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, "r") as f:
                pid_str = f.read().strip()
                if pid_str:
                    pid = int(pid_str)
                    if is_pid_alive(pid):
                        is_running = True
                        active_pid = pid
        except Exception:
            pass

    # 检查原生托盘主程序是否处于活跃中
    if not is_running:
        if is_tray_app_running():
            is_running = True

    # 读取监控的仓库数量
    repo_count = 0
    state_file = os.path.join(BASE_DIR, "repo_states.json")
    if os.path.exists(state_file):
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                repo_count = len(json.load(f))
        except Exception:
            pass

    log_size_kb = 0
    if os.path.exists(LOG_FILE):
        try:
            log_size_kb = round(os.path.getsize(LOG_FILE) / 1024, 1)
        except Exception:
            pass

    return {
        "running": is_running,
        "pid": active_pid,
        "repo_count": repo_count,
        "log_size_kb": log_size_kb,
        "desktop_shortcut": is_desktop_shortcut_installed(),
        "start_menu_shortcut": is_start_menu_shortcut_installed(),
        "autostart": is_autostart_enabled(),
        "tortoisesvn_hook": is_tortoisesvn_hook_installed()
    }

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200

def start_service() -> bool:
    """启动后台守护服务 (启动原生托盘应用及 Python 监控引擎，完全独立脱钩常驻)"""
    status = get_service_status()
    if status["running"]:
        return True
    try:
        flags = DETACHED_PROCESS | CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        if os.path.exists(EXE_PATH):
            subprocess.Popen([EXE_PATH, "--autostart"], cwd=BASE_DIR, creationflags=flags, close_fds=True)
        else:
            py_w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            if not os.path.exists(py_w):
                py_w = "pythonw.exe"
            main_py = os.path.join(BASE_DIR, "main.py")
            subprocess.Popen([py_w, "-X", "utf8", main_py, "--daemon", "--autostart"], cwd=BASE_DIR, creationflags=flags, close_fds=True)
        time.sleep(1.0)
        return True
    except Exception as e:
        print(f"[ERROR] Start service failed: {e}")
        return False

def stop_service() -> bool:
    """停止后台守护服务"""
    try:
        subprocess.run(["taskkill", "/F", "/IM", "SVN Risk Guard.exe"], capture_output=True)
        if os.path.exists(PID_FILE):
            try:
                with open(PID_FILE, "r") as f:
                    pid = int(f.read().strip())
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
                os.remove(PID_FILE)
            except Exception:
                pass
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"[ERROR] Stop service failed: {e}")
        return False

def restart_service() -> bool:
    """重启后台守护服务"""
    stop_service()
    time.sleep(0.5)
    return start_service()

# ----------------- 7. DeepSeek API 连通性测试 -----------------

def test_deepseek_api(api_key: str, api_base: str = "https://api.deepseek.com", model: str = "deepseek-flash", thinking_level: str = "high") -> Dict[str, Any]:
    """发送微型测试请求，实时校验 API Key 连通性与模型可用性"""
    import urllib.error
    import urllib.request

    if not api_key.strip():
        return {"success": False, "latency_ms": 0, "error": "API Key 不能为空！"}

    api_base = api_base.rstrip('/')
    if not api_base.endswith("/chat/completions"):
        endpoint = f"{api_base}/v1/chat/completions" if not api_base.endswith("/v1") else f"{api_base}/chat/completions"
    else:
        endpoint = api_base

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key.strip()}",
        "User-Agent": "SVN-Risk-Guard",
    }

    effort = (thinking_level or "").strip().lower()
    test_prompt = "请回复：OK"
    data = {
        "model": model.strip(),
        "messages": [{"role": "user", "content": test_prompt}],
        "max_tokens": 128,
    }
    if effort:
        data["reasoning_effort"] = effort

    start_time = time.time()
    try:
        resp_data = None
        for _ in range(2):
            req = urllib.request.Request(
                endpoint,
                data=json.dumps(data).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    resp_data = json.loads(resp.read().decode("utf-8"))
                    break
            except urllib.error.HTTPError as err:
                err_body = ""
                try:
                    err_body = err.read().decode("utf-8", errors="replace")
                except Exception:
                    pass
                lower = err_body.lower()
                if err.code == 400 and "reasoning_effort" in data and (
                    "reasoning_effort" in lower or "unknown" in lower or "unsupported" in lower or "extra" in lower
                ):
                    data.pop("reasoning_effort", None)
                    continue
                raise RuntimeError(f"HTTP {err.code}: {err_body or err}") from err

        latency_ms = int((time.time() - start_time) * 1000)
        message = (resp_data or {}).get("choices", [{}])[0].get("message", {})
        content = (message.get("content") or message.get("reasoning_content") or "").strip()
        return {
            "success": True,
            "latency_ms": latency_ms,
            "response": content,
            "model": model,
            "error": "",
        }
    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        return {
            "success": False,
            "latency_ms": latency_ms,
            "error": str(e),
        }

# ----------------- 8. 彻底卸载与全盘清理 -----------------

def nuclear_uninstall(clean_reports: bool = False, clean_logs: bool = False) -> Dict[str, bool]:
    """彻底卸载：终止进程、清除所有注册表、快捷方式、启动项"""
    results = {}

    # 1. 停止进程
    results["stop_service"] = stop_service()

    # 2. 清理注册表
    results["unregister_aumid"] = unregister_aumid()
    results["uninstall_hook"] = uninstall_tortoisesvn_hook()
    
    try:
        run_key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key_path, 0, winreg.KEY_ALL_ACCESS)
        for name in ["SVN 风险监控服务", "SVN Risk Monitor", "SVNRiskMonitor", "SVN Risk Guard", APP_DISPLAY_NAME]:
            try:
                winreg.DeleteValue(key, name)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        results["clean_registry_run"] = True
    except Exception:
        results["clean_registry_run"] = False

    # 3. 清理快捷方式
    results["remove_desktop"] = remove_desktop_shortcut()
    results["remove_start_menu"] = remove_start_menu_shortcut()
    results["disable_autostart"] = disable_autostart()

    # 4. 可选清理报告与日志
    if clean_reports:
        reports_dir = os.path.join(BASE_DIR, "reports")
        if os.path.exists(reports_dir):
            try:
                import shutil
                shutil.rmtree(reports_dir)
                results["clean_reports"] = True
            except Exception:
                results["clean_reports"] = False

    if clean_logs:
        for f_name in [LOG_FILE, PID_FILE, os.path.join(BASE_DIR, "repo_states.json"), os.path.join(BASE_DIR, "audit_queue.sqlite3")]:
            if os.path.exists(f_name):
                try:
                    os.remove(f_name)
                except Exception:
                    pass
        results["clean_logs"] = True

    return results
