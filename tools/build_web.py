"""Stage only runtime files and produce a static GitHub Pages directory."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from core.config import ROOT_DIR

PAGES_SERVER = "wss://stickshift-server.onrender.com"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=None, help="override the room service; ws:// is for local testing only")
    parser.add_argument("--pages", action="store_true", help="use the production room service by default")
    args = parser.parse_args()
    endpoint = args.server if args.server else PAGES_SERVER if args.pages else ""
    if args.pages and not endpoint.startswith("wss://"):
        parser.error("GitHub Pages requires a secure wss:// endpoint")
    work = ROOT_DIR / "build" / "web-app"
    site = ROOT_DIR / "build" / "pages"
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT_DIR / "main.py", work)
    ignore = shutil.ignore_patterns("__pycache__", "server.py", "settings.json", "controls.json", "gamepad.json", "match.json")
    for name in ("assets", "characters", "controls", "core", "data", "gameplay", "multiplayer", "rendering", "stages"):
        source = ROOT_DIR / name
        if source.exists():
            shutil.copytree(source, work / name, dirs_exist_ok=True, ignore=ignore)
    (work / "data" / "online.json").write_text(json.dumps({"url": endpoint}), encoding="utf-8")
    subprocess.run([sys.executable, "-m", "pygbag", "--build", "--ume_block", "0", str(work)],
                   check=True)
    site.mkdir(parents=True, exist_ok=True)
    shutil.copytree(work / "build" / "web", site / "game", dirs_exist_ok=True)
    shutil.copy2(ROOT_DIR / "web" / "index.html", site)
    shutil.copy2(ROOT_DIR / "web" / "bridge.js", site / "game")
    shutil.copy2(ROOT_DIR / "favicon.ico", site)
    index = site / "game" / "index.html"
    html = index.read_text(encoding="utf-8")
    # The Pygbag loading screen only needs video and fonts; don't initialize SDL audio while booting.
    html = html.replace("    pygame.init()", "    pygame.display.init()", 1)
    html = html.replace("<head>", '<head><script src="./bridge.js?v=2"></script>', 1)
    html = html.replace("</head>", """<style>
  body { background: #09101d !important; overflow: hidden; }
  #canvas { width: 100% !important; height: 100% !important; }
</style></head>""", 1)
    html = html.replace("<title>web-app</title>", "<title>StickShift</title>", 1)
    html = html.replace('<link rel="icon" type="image/png" href="favicon.png" sizes="16x16">',
                        '<link rel="icon" type="image/x-icon" href="../favicon.ico">', 1)
    index.write_text('<!doctype html>\n' + html, encoding="utf-8")
    (site / ".nojekyll").touch()
    print(f"Serve {site} over HTTP; do not open it as a file.")


if __name__ == "__main__":
    main()
