"""Free GitHub Releases in-app update checker and verified downloader."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from app_version import VERSION
import upgrade

BASE_DIR = Path(__file__).resolve().parent


def parse_version(raw: str) -> tuple[int, ...]:
    cleaned = (raw or "").strip().lstrip("vV")
    cleaned = cleaned.split("-", 1)[0].split("+", 1)[0]
    nums = [int(p) for p in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer(latest: str, current: str = VERSION) -> bool:
    a = list(parse_version(latest))
    b = list(parse_version(current))
    size = max(len(a), len(b))
    a.extend([0] * (size - len(a)))
    b.extend([0] * (size - len(b)))
    return tuple(a) > tuple(b)


def normalize_repo(raw: str) -> str:
    """Accept 'owner/repo' or 'https://github.com/owner/repo(.git)' and return 'owner/repo'."""
    text = (raw or "").strip()
    if not text:
        return ""
    if "://" in text:
        parsed = urllib.parse.urlparse(text)
        parts = [p for p in parsed.path.strip("/").split("/") if p]
        if len(parts) >= 2:
            owner, repo = parts[0], parts[1]
            if repo.endswith(".git"):
                repo = repo[:-4]
            return f"{owner}/{repo}"
        return ""
    text = text.strip("/")
    if text.endswith(".git"):
        text = text[:-4]
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", text):
        return text
    return ""


def apply_download_proxy(url: str, proxy_prefix: str = "") -> str:
    prefix = (proxy_prefix or "").strip()
    if not prefix or not url:
        return url
    if not prefix.endswith("/"):
        prefix += "/"
    return prefix + url


def _headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    return {
        "User-Agent": f"SVN-Risk-Guard/{VERSION}",
        "Accept": accept,
    }


def _select_release_assets(assets: list) -> tuple[Optional[dict], Optional[dict]]:
    zip_asset = None
    sha_asset = None
    for item in assets or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        lower = name.lower()
        if lower.endswith("-windows.zip") and "svn-risk-guard" in lower:
            zip_asset = item
        elif lower.endswith(".zip") and zip_asset is None:
            zip_asset = item
        elif lower.endswith(".zip.sha256"):
            sha_asset = item
    return zip_asset, sha_asset


def _check_github_web_fallback(
    slug: str,
    current_version: str,
    timeout: int = 12,
) -> dict:
    """Resolve latest release via github.com redirect + expanded_assets (no API rate limit)."""
    latest_url = f"https://github.com/{slug}/releases/latest"
    req = urllib.request.Request(latest_url, headers=_headers("text/html"), method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        final_url = resp.geturl() or latest_url

    m = re.search(r"/releases/tag/([^/?#]+)", final_url)
    if not m:
        return {
            "ok": False,
            "error": f"仓库 {slug} 尚未发布正式 Release，或仓库为私有。",
            "current_version": current_version,
            "repo": slug,
        }
    tag = urllib.parse.unquote(m.group(1)).strip()
    latest_ver = tag.lstrip("vV")

    assets: list[dict] = []
    expanded_url = f"https://github.com/{slug}/releases/expanded_assets/{urllib.parse.quote(tag)}"
    try:
        exp_req = urllib.request.Request(expanded_url, headers=_headers("text/html"), method="GET")
        with urllib.request.urlopen(exp_req, timeout=timeout) as exp_resp:
            html_body = exp_resp.read().decode("utf-8", errors="ignore")
        seen: set[str] = set()
        for rel_href in re.findall(r'href="(/[^"]+/releases/download/[^"]+)"', html_body):
            full_url = "https://github.com" + rel_href
            if full_url in seen:
                continue
            seen.add(full_url)
            name = urllib.parse.unquote(rel_href.rsplit("/", 1)[-1])
            assets.append({"name": name, "size": 0, "browser_download_url": full_url})
    except Exception:
        pass

    zip_asset, sha_asset = _select_release_assets(assets)
    zip_name = str((zip_asset or {}).get("name") or f"SVN-Risk-Guard-{latest_ver}-Windows.zip")
    zip_url = str(
        (zip_asset or {}).get("browser_download_url")
        or f"https://github.com/{slug}/releases/download/{tag}/{zip_name}"
    )
    sha_url = str(
        (sha_asset or {}).get("browser_download_url")
        or f"https://github.com/{slug}/releases/download/{tag}/{zip_name}.sha256"
    )

    return {
        "ok": True,
        "repo": slug,
        "current_version": current_version,
        "latest_version": latest_ver,
        "tag_name": tag,
        "has_update": bool(latest_ver and zip_url and is_newer(latest_ver, current_version)),
        "release_notes": "",
        "published_at": "",
        "html_url": final_url,
        "zip_name": zip_name,
        "zip_size": int((zip_asset or {}).get("size") or 0),
        "zip_url": zip_url,
        "sha256_url": sha_url,
        "error": "",
    }


def check_github_update(
    repo: str,
    current_version: str = VERSION,
    timeout: int = 12,
) -> dict:
    """Query GitHub Releases latest endpoint for a public repository."""
    slug = normalize_repo(repo)
    if not slug:
        return {
            "ok": False,
            "error": "请先填写有效的 GitHub 仓库地址（格式：owner/repo）",
            "current_version": current_version,
        }

    api_url = f"https://api.github.com/repos/{slug}/releases/latest"
    req = urllib.request.Request(api_url, headers=_headers(), method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 429):
            try:
                return _check_github_web_fallback(slug, current_version, timeout=timeout)
            except Exception as fb_exc:
                return {
                    "ok": False,
                    "error": f"GitHub API 限流且网页回退失败：{fb_exc}",
                    "current_version": current_version,
                    "repo": slug,
                }
        if exc.code == 404:
            msg = f"仓库 {slug} 尚未发布正式 Release，或仓库为私有（免费在线更新需设为 Public 仓库）。"
        else:
            msg = f"GitHub 接口返回 HTTP {exc.code}"
        return {"ok": False, "error": msg, "current_version": current_version, "repo": slug}
    except Exception as exc:
        try:
            return _check_github_web_fallback(slug, current_version, timeout=timeout)
        except Exception:
            return {
                "ok": False,
                "error": f"无法连接 GitHub：{exc}",
                "current_version": current_version,
                "repo": slug,
            }

    tag = str(payload.get("tag_name") or "").strip()
    latest_ver = tag.lstrip("vV") or str(payload.get("name") or "").strip()
    zip_asset, sha_asset = _select_release_assets(payload.get("assets") or [])
    zip_url = str((zip_asset or {}).get("browser_download_url") or "")
    sha_url = str((sha_asset or {}).get("browser_download_url") or "")

    return {
        "ok": True,
        "repo": slug,
        "current_version": current_version,
        "latest_version": latest_ver,
        "tag_name": tag,
        "has_update": bool(latest_ver and zip_url and is_newer(latest_ver, current_version)),
        "release_notes": str(payload.get("body") or "").strip(),
        "published_at": str(payload.get("published_at") or ""),
        "html_url": str(payload.get("html_url") or f"https://github.com/{slug}/releases"),
        "zip_name": str((zip_asset or {}).get("name") or ""),
        "zip_size": int((zip_asset or {}).get("size") or 0),
        "zip_url": zip_url,
        "sha256_url": sha_url,
        "error": "" if zip_url else "最新 Release 中未找到 Windows ZIP 安装包附件",
    }


def _download_bytes(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers=_headers("*/*"), method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def verify_sha256_file(file_path: Path, expected_text: str) -> None:
    tokens = (expected_text or "").strip().split()
    if not tokens or not re.fullmatch(r"[0-9a-fA-F]{64}", tokens[0]):
        raise ValueError("SHA-256 校验文件格式无效")
    expected = tokens[0].lower()
    h = hashlib.sha256()
    with file_path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    actual = h.hexdigest().lower()
    if actual != expected:
        raise ValueError(f"安装包 SHA-256 校验不一致，已中止升级（期望 {expected[:12]}…，实际 {actual[:12]}…）")


class UpdateDownloadJob:
    """Thread-safe background downloader with SHA-256 verification and detached zero-fragment apply."""

    def __init__(self):
        self._lock = threading.Lock()
        self._state = {
            "active": False,
            "phase": "idle",  # idle | downloading | verifying | applying | ready | error
            "percent": 0,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "version": "",
            "message": "",
            "error": "",
        }

    def snapshot(self) -> dict:
        with self._lock:
            return dict(self._state)

    def _update(self, **kwargs):
        with self._lock:
            self._state.update(kwargs)

    def start(
        self,
        zip_url: str,
        version: str,
        target_dir: Path = BASE_DIR,
        sha256_url: str = "",
        download_proxy: str = "",
    ) -> bool:
        with self._lock:
            if self._state["active"]:
                return False
            self._state.update(
                active=True,
                phase="downloading",
                percent=0,
                downloaded_bytes=0,
                total_bytes=0,
                version=version,
                message="正在连接 GitHub 下载更新包…",
                error="",
            )

        threading.Thread(
            target=self._run,
            args=(zip_url, version, target_dir, sha256_url, download_proxy),
            daemon=True,
        ).start()
        return True

    def _run(
        self,
        zip_url: str,
        version: str,
        target_dir: Path,
        sha256_url: str,
        download_proxy: str,
    ):
        safe_ver = re.sub(r"[^0-9A-Za-z._-]+", "_", version or "latest")
        tmp_zip = Path(tempfile.gettempdir()) / f"svn-risk-guard-update-{safe_ver}-{os.getpid()}.zip"
        try:
            final_zip_url = apply_download_proxy(zip_url, download_proxy)
            req = urllib.request.Request(final_zip_url, headers=_headers("application/octet-stream"), method="GET")
            with urllib.request.urlopen(req, timeout=60) as resp:
                total = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                self._update(total_bytes=total, message="正在下载新版安装包…")
                with tmp_zip.open("wb") as out:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        out.write(chunk)
                        downloaded += len(chunk)
                        pct = int(round((downloaded / total) * 100)) if total > 0 else 50
                        self._update(
                            downloaded_bytes=downloaded,
                            total_bytes=total,
                            percent=min(99, pct),
                        )

            self._update(phase="verifying", percent=100, message="正在校验安装包完整性…")
            if sha256_url:
                sha_text = _download_bytes(apply_download_proxy(sha256_url, download_proxy), timeout=20).decode("ascii", errors="ignore")
                verify_sha256_file(tmp_zip, sha_text)

            upgrade.inspect_release_zip(tmp_zip)

            self._update(phase="applying", message=f"校验通过，正在切换至 v{version} 并重启…")
            upgrade.spawn_detached_upgrade(tmp_zip, target_dir, delete_zip=True)
            self._update(active=False, phase="ready", message=f"已启动 v{version} 升级流程，应用即将重启…")
        except Exception as exc:
            tmp_zip.unlink(missing_ok=True)
            self._update(
                active=False,
                phase="error",
                error=str(exc),
                message=f"更新失败：{exc}",
            )
