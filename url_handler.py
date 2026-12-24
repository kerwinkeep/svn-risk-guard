import os
import sys
import urllib.parse
import webbrowser
import subprocess

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def handle_url(url: str):
    if not url:
        return
    parsed = urllib.parse.urlparse(url)
    # svnriskguard://report?path=...
    if parsed.netloc == "report" or parsed.path == "report" or "report" in url:
        qs = urllib.parse.parse_qs(parsed.query)
        if "path" in qs:
            target_path = qs["path"][0]
            if os.path.exists(target_path):
                try:
                    webbrowser.open(f"file:///{target_path.replace('\\', '/')}")
                except Exception:
                    os.startfile(target_path)
    elif "controlcenter" in url:
        script = os.path.join(BASE_DIR, "control_center.py")
        subprocess.Popen([sys.executable, script], cwd=BASE_DIR)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        handle_url(sys.argv[1])
