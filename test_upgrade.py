import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import upgrade


def _make_release_zip(path: Path, version: str, files: dict[str, bytes]):
    managed = sorted(files.keys())
    manifest = {"version": version, "managed_files": managed}
    with ZipFile(path, "w") as zf:
        for rel, content in files.items():
            zf.writestr(f"SVN Risk Guard/{rel}", content)
        zf.writestr("SVN Risk Guard/manifest.json", json.dumps(manifest, indent=2).encode("utf-8"))


class UpgradeTests(unittest.TestCase):
    def test_upgrade_preserves_user_data_prunes_obsolete_and_leaves_no_fragments(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install_dir = root / "install"
            install_dir.mkdir()

            # Simulate existing v4.0.0 installation + user data + legacy fragments
            (install_dir / "SVN Risk Guard.exe").write_bytes(b"old-exe")
            (install_dir / "main.py").write_text("# old main", encoding="utf-8")
            (install_dir / "app_version.py").write_text('VERSION = "4.0.0"\n', encoding="utf-8")
            (install_dir / "old_removed_module.py").write_text("# obsolete", encoding="utf-8")
            (install_dir / "sub_old").mkdir()
            (install_dir / "sub_old" / "dead.txt").write_text("x", encoding="utf-8")
            (install_dir / "tray_app.py").write_text("# legacy", encoding="utf-8")
            (install_dir / "manifest.json").write_text(
                json.dumps({
                    "version": "4.0.0",
                    "managed_files": [
                        "SVN Risk Guard.exe", "main.py", "app_version.py",
                        "old_removed_module.py", "sub_old/dead.txt",
                    ],
                }),
                encoding="utf-8",
            )
            # User private files & legacy backup fragment
            (install_dir / "config.json").write_text('{"api_key":"secret"}', encoding="utf-8")
            (install_dir / "ai_rules.md").write_text("# My custom team rules", encoding="utf-8")
            (install_dir / "reports").mkdir()
            (install_dir / "reports" / "r1.html").write_text("<html>report</html>", encoding="utf-8")
            (install_dir / ".update-backup-2.3.0-old").mkdir()
            (install_dir / ".update-backup-2.3.0-old" / "junk.txt").write_text("junk", encoding="utf-8")

            # Build v4.1.0 release ZIP
            new_zip = root / "SVN-Risk-Guard-4.1.0-Windows.zip"
            _make_release_zip(new_zip, "4.1.0", {
                "SVN Risk Guard.exe": b"new-exe-4.1.0",
                "main.py": b"# new main 4.1.0",
                "app_version.py": b'VERSION = "4.1.0"\n',
                "ai_rules.md": b"# default rules should NOT overwrite custom",
                "web_ui/app.js": b"// new ui",
            })

            res = upgrade.perform_upgrade(
                new_zip, install_dir, stop_running=False, relaunch=False, refresh_shortcuts=False
            )

            self.assertTrue(res["ok"])
            self.assertEqual(res["version"], "4.1.0")
            # Program files updated
            self.assertEqual((install_dir / "SVN Risk Guard.exe").read_bytes(), b"new-exe-4.1.0")
            self.assertEqual((install_dir / "web_ui" / "app.js").read_text(encoding="utf-8"), "// new ui")
            # User data preserved untouched
            self.assertEqual((install_dir / "config.json").read_text(encoding="utf-8"), '{"api_key":"secret"}')
            self.assertEqual((install_dir / "ai_rules.md").read_text(encoding="utf-8"), "# My custom team rules")
            self.assertTrue((install_dir / "reports" / "r1.html").is_file())
            # Obsolete files, empty dirs, and legacy backups pruned
            self.assertFalse((install_dir / "old_removed_module.py").exists())
            self.assertFalse((install_dir / "sub_old").exists())
            self.assertFalse((install_dir / "tray_app.py").exists())
            self.assertFalse((install_dir / ".update-backup-2.3.0-old").exists())
            # New manifest persisted
            m = json.loads((install_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(m["version"], "4.1.0")

    def test_rollback_restores_previous_version_on_copy_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install_dir = root / "install"
            install_dir.mkdir()
            (install_dir / "SVN Risk Guard.exe").write_bytes(b"v1-exe")
            (install_dir / "main.py").write_text("# v1 main", encoding="utf-8")
            (install_dir / "app_version.py").write_text('VERSION = "4.0.0"\n', encoding="utf-8")

            new_zip = root / "SVN-Risk-Guard-4.1.0-Windows.zip"
            _make_release_zip(new_zip, "4.1.0", {
                "SVN Risk Guard.exe": b"v2-exe",
                "main.py": b"# v2 main",
                "app_version.py": b'VERSION = "4.1.0"\n',
            })

            real_copy = upgrade._copy_with_retry
            calls = {"n": 0}

            def failing_copy(src, dst, retries=8):
                calls["n"] += 1
                if dst.name == "main.py" and calls["n"] <= 3:
                    raise PermissionError("simulated lock")
                return real_copy(src, dst, retries=retries)

            with patch.object(upgrade, "_copy_with_retry", side_effect=failing_copy):
                with self.assertRaises(PermissionError):
                    upgrade.perform_upgrade(
                        new_zip, install_dir, stop_running=False, relaunch=False, refresh_shortcuts=False
                    )

            # Previous version fully intact after rollback
            self.assertEqual((install_dir / "SVN Risk Guard.exe").read_bytes(), b"v1-exe")
            self.assertEqual((install_dir / "main.py").read_text(encoding="utf-8"), "# v1 main")

    def test_rejects_invalid_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_zip = Path(tmp) / "invalid.zip"
            with ZipFile(bad_zip, "w") as zf:
                zf.writestr("random.txt", "hello")
            with self.assertRaises(ValueError):
                upgrade.inspect_release_zip(bad_zip)


if __name__ == "__main__":
    unittest.main()
