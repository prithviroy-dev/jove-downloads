"""Publish one installer to the downloads page, removing the one it replaces.

    python publish.py <app> <platform> <installer file> <version>

  app       upscale-studio | frames
  platform  windows | mac-apple-silicon | mac-intel
  example   python publish.py upscale-studio windows JOVE-Upscale-Studio-2.1.7-Setup.exe 2.1.7

The file is uploaded to the app's release as e.g. "JOVE-Upscale-Studio-2.1.7-Windows-Setup.exe".
Every other file in that release for the same platform (the previous version) is then deleted, so the
release only ever holds the current installers. Needs the GitHub CLI (`gh`) signed in as prithviroy-dev.
It prints the new download link: paste it into the site's assets/downloads.js.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = "prithviroy-dev/jove-downloads"
APPS = {"upscale-studio": ("JOVE Upscale Studio", "JOVE-Upscale-Studio"), "frames": ("JOVE Frames", "JOVE-Frames")}
PLATFORMS = {"windows": ("-Windows-Setup", ".exe"), "mac-apple-silicon": ("-Mac-AppleSilicon", ".dmg"),
             "mac-intel": ("-Mac-Intel", ".dmg")}


def gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main() -> int:
    if len(sys.argv) != 5 or sys.argv[1] not in APPS or sys.argv[2] not in PLATFORMS:
        print(__doc__)
        return 2
    app, platform, source, version = sys.argv[1], sys.argv[2], Path(sys.argv[3]), sys.argv[4]
    title, prefix = APPS[app]
    marker, extension = PLATFORMS[platform]
    if source.suffix.lower() != extension:
        raise SystemExit(f"{platform} needs a {extension} file, got {source.name}")
    head = source.read_bytes()[:2] if extension == ".exe" else b""
    if extension == ".exe" and head != b"MZ":
        raise SystemExit(f"{source.name} is not a Windows installer")
    name = f"{prefix}-{version}{marker}{extension}"

    try:
        gh("release", "view", app, "--repo", REPO)
    except subprocess.CalledProcessError:
        gh("release", "create", app, "--repo", REPO, "--title", title, "--notes",
           f"Current {title} installers. Each new version replaces the previous one.", "--latest=false")

    with tempfile.TemporaryDirectory() as folder:
        upload = Path(folder) / name
        shutil.copyfile(source, upload)
        gh("release", "upload", app, str(upload), "--repo", REPO, "--clobber")

    assets = json.loads(gh("release", "view", app, "--repo", REPO, "--json", "assets"))["assets"]
    for asset in assets:
        if asset["name"] != name and asset["name"].startswith(prefix + "-") and asset["name"].endswith(marker + extension):
            gh("release", "delete-asset", app, asset["name"], "--repo", REPO, "--yes")
            print(f"deleted the previous {asset['name']}")
    size = round(source.stat().st_size / 1_000_000)
    print(f"uploaded {name} ({size} MB)")
    print(f"https://github.com/{REPO}/releases/download/{app}/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
