"""Manifest-driven, zero-fragment in-place upgrader for SVN Risk Guard."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import BadZipFile, ZipFile

PROTECTED_USER_FILES = frozenset({
    "config.json",
    "repo_states.json",
    "watch_states.json",
    "audit_queue.sqlite3",
    "svn_monitor.log",
    "svn_monitor.pid",
    "diagnostics-report.md",
    ".provider_models_cache.json",
    ".models_dev_cache.json",
})

PRESERVE_IF_EXISTS = frozenset({"ai_rules.md"})

LEGACY_OBSOLETE_FILES = frozenset({
    "tray_app.py",
    "start_silent.vbs",
    "post_commit_hook.bat",
})

REQUIRED_PACKAGE_FILES = (
    "SVN Risk Guard.exe",
    "main.py",
    "app_version.py",
)

CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def _norm_rel(rel: str) -> str:
    cleaned = rel.replace("\\", "/").lstrip("/")
    if not cleaned or ".." in cleaned.split("/"):
        raise ValueError(f"Unsafe relative path in archive: {rel}")
    return cleaned


def _strip_zip_prefix(names: list[str]) -> tuple[str, dict[str, str]]:
    """Map normalized relative path -> archive member name."""
    file_names = [n for n in names if not n.endswith("/")]
    if not file_names:
        raise ValueError("发布包为空")
    first_parts = {n.split("/", 1)[0] for n in file_names if "/" in n}
    prefix = ""
    if len(first_parts) == 1 and all("/" in n for n in file_names):
        prefix = next(iter(first_parts)) + "/"
    mapping: dict[str, str] = {}
    for member in file_names:
        rel = member[len(prefix):] if prefix and member.startswith(prefix) else member
        mapping[_norm_rel(rel)] = member
    return prefix, mapping


def inspect_release_zip(zip_path: Path | str) -> dict:
    """Validate a release ZIP and return version and managed file metadata."""
    zpath = Path(zip_path).resolve()
    if not zpath.is_file():
        raise FileNotFoundError(f"找不到升级包：{zpath}")
    try:
        with ZipFile(zpath, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise ValueError(f"升级包已损坏：{bad}")
            _, mapping = _strip_zip_prefix(zf.namelist())
            missing = [req for req in REQUIRED_PACKAGE_FILES if req not in mapping]
            if missing:
                raise ValueError("不是有效的 SVN Risk Guard 发布包，缺少：" + "、".join(missing))

            manifest = {}
            if "manifest.json" in mapping:
                manifest = json.loads(zf.read(mapping["manifest.json"]).decode("utf-8"))
            version = str(manifest.get("version") or "").strip()
            if not version and "app_version.py" in mapping:
                txt = zf.read(mapping["app_version.py"]).decode("utf-8", errors="ignore")
                for line in txt.splitlines():
                    if line.strip().startswith("VERSION"):
                        version = line.split("=", 1)[1].strip().strip("\"'")
                        break

            managed = sorted(
                rel for rel in mapping.keys()
                if rel not in PROTECTED_USER_FILES and not rel.startswith("reports/")
            )
            return {
                "zip_path": str(zpath),
                "version": version or "unknown",
                "file_count": len(managed),
                "managed_files": managed,
                "has_manifest": "manifest.json" in mapping,
            }
    except BadZipFile as exc:
        raise ValueError("无效的 ZIP 压缩包格式") from exc


def _read_installed_manifest(target_dir: Path) -> set[str]:
    manifest_path = target_dir / "manifest.json"
    if not manifest_path.is_file():
        return set()
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        files = data.get("managed_files") or []
        return {_norm_rel(f) for f in files if isinstance(f, str)}
    except Exception:
        return set()


def _stop_target_processes(target_dir: Path):
    if sys.platform != "win32":
        return
    subprocess.run(["taskkill", "/F", "/IM", "SVN Risk Guard.exe"], capture_output=True, creationflags=CREATE_NO_WINDOW)
    pid_file = target_dir / "svn_monitor.pid"
    if pid_file.is_file():
        try:
            pid = int(pid_file.read_text(encoding="ascii").strip())
            subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, creationflags=CREATE_NO_WINDOW)
        except Exception:
            pass
        pid_file.unlink(missing_ok=True)
    # Terminate any python/pythonw process running scripts inside target_dir
    escaped = str(target_dir).replace("\\", "\\\\").replace("'", "''")
    ps = (
        f"Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe'\" | "
        f"Where-Object {{ $_.CommandLine -like '*{escaped}*' -and $_.ProcessId -ne {os.getpid()} }} | "
        f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW,
        )
    except Exception:
        pass
    time.sleep(0.8)


def _copy_with_retry(src: Path, dst: Path, retries: int = 8):
    dst.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for attempt in range(retries):
        try:
            shutil.copy2(src, dst)
            return
        except OSError as err:
            last_err = err
            time.sleep(0.25 * (attempt + 1))
    raise last_err


def _remove_empty_parents(start_dir: Path, stop_dir: Path):
    cur = start_dir
    stop = stop_dir.resolve()
    while cur.resolve() != stop:
        try:
            cur.rmdir()
        except OSError:
            break
        cur = cur.parent


def _cleanup_fragments(target_dir: Path):
    # Remove stale __pycache__ directories and legacy .update-backup-* folders
    pycache = target_dir / "__pycache__"
    if pycache.is_dir():
        shutil.rmtree(pycache, ignore_errors=True)
    for item in target_dir.iterdir():
        if item.is_dir() and item.name.startswith(".update-backup-"):
            shutil.rmtree(item, ignore_errors=True)


def _refresh_shortcuts(target_dir: Path):
    if sys.platform != "win32":
        return
    try:
        sys.path.insert(0, str(target_dir))
        import importlib
        import system_manager
        importlib.reload(system_manager)
        if system_manager.is_desktop_shortcut_installed():
            system_manager.create_desktop_shortcut()
        if system_manager.is_start_menu_shortcut_installed():
            system_manager.create_start_menu_shortcut()
            system_manager.register_aumid()
        if system_manager.is_autostart_enabled():
            system_manager.enable_autostart()
    except Exception:
        pass


def _relaunch_app(target_dir: Path):
    if sys.platform != "win32":
        return
    exe = target_dir / "SVN Risk Guard.exe"
    if exe.is_file():
        flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
        subprocess.Popen([str(exe)], cwd=str(target_dir), creationflags=flags, close_fds=True)


def perform_upgrade(
    zip_path: Path | str,
    target_dir: Path | str,
    stop_running: bool = True,
    relaunch: bool = True,
    refresh_shortcuts: bool = True,
) -> dict:
    """Perform an atomic, zero-fragment upgrade from zip_path into target_dir."""
    info = inspect_release_zip(zip_path)
    zpath = Path(info["zip_path"])
    target = Path(target_dir).resolve()
    if not target.is_dir():
        raise FileNotFoundError(f"目标安装目录不存在：{target}")

    old_managed = _read_installed_manifest(target)
    new_managed = set(info["managed_files"])
    prunable = (old_managed | LEGACY_OBSOLETE_FILES) - new_managed - PROTECTED_USER_FILES - PRESERVE_IF_EXISTS

    with tempfile.TemporaryDirectory(prefix="svn-risk-guard-stage-") as stage_raw, \
            tempfile.TemporaryDirectory(prefix="svn-risk-guard-rollback-") as rollback_raw:
        stage_dir = Path(stage_raw)
        rollback_dir = Path(rollback_raw)

        # 1. Extract all managed files into temp staging first (never touches target yet)
        with ZipFile(zpath, "r") as zf:
            _, mapping = _strip_zip_prefix(zf.namelist())
            for rel in info["managed_files"]:
                out = stage_dir / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(zf.read(mapping[rel]))

        # 2. Stop running application processes so EXE / DLLs are unlocked
        if stop_running:
            _stop_target_processes(target)

        # 3. Backup existing managed & prunable files into %TEMP% for automatic rollback
        backed_up: list[str] = []
        created_new: list[str] = []
        try:
            for rel in sorted((new_managed | prunable) - PROTECTED_USER_FILES):
                dst = target / rel
                if dst.is_file():
                    rb = rollback_dir / rel
                    rb.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dst, rb)
                    backed_up.append(rel)

            # 4. Copy staged files into target (preserving existing ai_rules.md)
            updated_count = 0
            for rel in sorted(info["managed_files"]):
                dst = target / rel
                if rel in PRESERVE_IF_EXISTS and dst.is_file():
                    continue
                if not dst.exists():
                    created_new.append(rel)
                _copy_with_retry(stage_dir / rel, dst)
                updated_count += 1

            # 5. Write authoritative manifest.json
            manifest_payload = {
                "version": info["version"],
                "managed_files": sorted(info["managed_files"]),
            }
            (target / "manifest.json").write_text(
                json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
                newline="\r\n",
            )

            # 6. Prune obsolete files & clean fragments
            removed: list[str] = []
            for rel in sorted(prunable):
                old_file = target / rel
                if old_file.is_file():
                    old_file.unlink(missing_ok=True)
                    removed.append(rel)
                    _remove_empty_parents(old_file.parent, target)

            _cleanup_fragments(target)
        except Exception:
            # Automatic rollback from %TEMP%
            for rel in created_new:
                (target / rel).unlink(missing_ok=True)
            for rel in backed_up:
                rb = rollback_dir / rel
                if rb.is_file():
                    try:
                        _copy_with_retry(rb, target / rel, retries=3)
                    except OSError:
                        pass
            raise

    if refresh_shortcuts:
        _refresh_shortcuts(target)
    if relaunch:
        _relaunch_app(target)

    return {
        "ok": True,
        "version": info["version"],
        "updated_files": updated_count,
        "removed_files": removed,
    }


def spawn_detached_upgrade(zip_path: Path | str, target_dir: Path | str, delete_zip: bool = False) -> bool:
    """Copy upgrader script to %TEMP% and launch detached so target files can be unlocked and replaced."""
    inspect_release_zip(zip_path)
    temp_script = Path(tempfile.gettempdir()) / f"svn_risk_guard_upgrader_{os.getpid()}.py"
    shutil.copy2(Path(__file__).resolve(), temp_script)

    py_exe = Path(sys.executable)
    pyw = py_exe.with_name("pythonw.exe")
    runner = str(pyw if pyw.is_file() else py_exe)

    flags = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW if sys.platform == "win32" else 0
    cmd = [
        runner, "-B", "-X", "utf8", str(temp_script),
        "--zip", str(Path(zip_path).resolve()),
        "--target", str(Path(target_dir).resolve()),
        "--relaunch", "--self-delete",
    ]
    if delete_zip:
        cmd.append("--delete-zip")
    subprocess.Popen(
        cmd,
        cwd=tempfile.gettempdir(),
        creationflags=flags,
        close_fds=True,
    )
    return True


def _pick_zip_dialog() -> str:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    picked = filedialog.askopenfilename(
        title="选择新版 SVN Risk Guard 发布包 (.zip)",
        filetypes=[("SVN Risk Guard 发布包", "*.zip"), ("所有文件", "*.*")],
    )
    root.destroy()
    return picked or ""


def main():
    parser = argparse.ArgumentParser(description="SVN Risk Guard 零碎片一键升级工具")
    parser.add_argument("--zip", default="", help="新版发布包 .zip 路径（留空则弹出文件选择框）")
    parser.add_argument("--target", default=str(Path(__file__).resolve().parent), help="当前安装目录")
    parser.add_argument("--relaunch", action="store_true", help="升级完成后自动重启应用")
    parser.add_argument("--no-stop", action="store_true", help="不自动终止进程")
    parser.add_argument("--self-delete", action="store_true", help="退出前删除临时升级脚本自身")
    parser.add_argument("--delete-zip", action="store_true", help="升级完成后删除临时下载的 ZIP 文件")
    args = parser.parse_args()

    zip_path = ""
    try:
        zip_path = args.zip.strip() or _pick_zip_dialog()
        if not zip_path:
            print("已取消升级。")
            return 0
        res = perform_upgrade(
            zip_path=zip_path,
            target_dir=args.target,
            stop_running=not args.no_stop,
            relaunch=args.relaunch,
        )
        print(f"[成功] 已升级至 v{res['version']}（更新 {res['updated_files']} 个文件，清理 {len(res['removed_files'])} 个过期文件）。")
        return 0
    except Exception as exc:
        print(f"[失败] 升级中止（已保持原有文件完整）：{exc}", file=sys.stderr)
        return 1
    finally:
        if args.delete_zip and zip_path:
            try:
                Path(zip_path).unlink(missing_ok=True)
            except OSError:
                pass
        if args.self_delete:
            try:
                Path(__file__).unlink(missing_ok=True)
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
