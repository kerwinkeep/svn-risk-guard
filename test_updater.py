import hashlib
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import updater


class _FakeResp:
    def __init__(self, payload: bytes, url: str = ""):
        self._data = payload
        self._url = url

    def read(self):
        return self._data

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class UpdaterTests(unittest.TestCase):
    def test_version_comparison_and_repo_normalization(self):
        self.assertTrue(updater.is_newer("4.2.0", "4.1.0"))
        self.assertTrue(updater.is_newer("v4.10.0", "4.2.9"))
        self.assertFalse(updater.is_newer("4.2.0", "4.2.0"))
        self.assertFalse(updater.is_newer("4.1.9", "4.2.0"))

        self.assertEqual(updater.normalize_repo("alice/svn-risk-guard"), "alice/svn-risk-guard")
        self.assertEqual(updater.normalize_repo("https://github.com/alice/svn-risk-guard.git"), "alice/svn-risk-guard")
        self.assertEqual(updater.normalize_repo("https://github.com/alice/svn-risk-guard/releases"), "alice/svn-risk-guard")
        self.assertEqual(updater.normalize_repo("invalid repo"), "")

    def test_download_proxy_helper(self):
        url = "https://github.com/alice/repo/releases/download/v4.3.0/app.zip"
        self.assertEqual(updater.apply_download_proxy(url, ""), url)
        self.assertEqual(
            updater.apply_download_proxy(url, "https://ghfast.top"),
            "https://ghfast.top/" + url,
        )

    def test_check_github_update_parses_release_and_assets(self):
        release = {
            "tag_name": "v4.3.0",
            "body": "- 新增自动更新",
            "published_at": "2026-12-25T08:00:00Z",
            "html_url": "https://github.com/alice/svn-risk-guard/releases/tag/v4.3.0",
            "assets": [
                {
                    "name": "SVN-Risk-Guard-4.3.0-Windows.zip",
                    "size": 620000,
                    "browser_download_url": "https://github.com/alice/svn-risk-guard/releases/download/v4.3.0/SVN-Risk-Guard-4.3.0-Windows.zip",
                },
                {
                    "name": "SVN-Risk-Guard-4.3.0-Windows.zip.sha256",
                    "size": 98,
                    "browser_download_url": "https://github.com/alice/svn-risk-guard/releases/download/v4.3.0/SVN-Risk-Guard-4.3.0-Windows.zip.sha256",
                },
            ],
        }
        with patch("urllib.request.urlopen", return_value=_FakeResp(json.dumps(release).encode("utf-8"))):
            res = updater.check_github_update("alice/svn-risk-guard", current_version="4.2.0")
        self.assertTrue(res["ok"])
        self.assertTrue(res["has_update"])
        self.assertEqual(res["latest_version"], "4.3.0")
        self.assertTrue(res["zip_url"].endswith(".zip"))
        self.assertTrue(res["sha256_url"].endswith(".sha256"))

    def test_rate_limit_403_falls_back_to_web_release_page(self):
        expanded_html = (
            '<a href="/alice/svn-risk-guard/releases/download/v4.3.0/SVN-Risk-Guard-4.3.0-Windows.zip">zip</a>'
            '<a href="/alice/svn-risk-guard/releases/download/v4.3.0/SVN-Risk-Guard-4.3.0-Windows.zip.sha256">sha</a>'
        ).encode("utf-8")

        def fake_urlopen(req, timeout=12):
            url = req.full_url
            if "api.github.com" in url:
                raise urllib.error.HTTPError(url, 403, "rate limit exceeded", {}, None)
            if "/releases/latest" in url:
                return _FakeResp(b"", url="https://github.com/alice/svn-risk-guard/releases/tag/v4.3.0")
            if "/releases/expanded_assets/" in url:
                return _FakeResp(expanded_html, url=url)
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("urllib.request.urlopen", side_effect=fake_urlopen):
            res = updater.check_github_update("alice/svn-risk-guard", current_version="4.2.0")
        self.assertTrue(res["ok"])
        self.assertTrue(res["has_update"])
        self.assertEqual(res["latest_version"], "4.3.0")
        self.assertEqual(res["zip_name"], "SVN-Risk-Guard-4.3.0-Windows.zip")
        self.assertTrue(res["sha256_url"].endswith(".sha256"))

    def test_sha256_verification_passes_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "pkg.zip"
            p.write_bytes(b"clean-release-bytes")
            digest = hashlib.sha256(b"clean-release-bytes").hexdigest()
            updater.verify_sha256_file(p, f"{digest}  SVN-Risk-Guard-4.3.0-Windows.zip\n")
            with self.assertRaises(ValueError):
                updater.verify_sha256_file(p, "0" * 64 + "  SVN-Risk-Guard-4.3.0-Windows.zip\n")


if __name__ == "__main__":
    unittest.main()
