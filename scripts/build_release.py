"""Build the Windows release package.

Writes to dist/:
  MediaRemote-<version>-windows.zip   versioned package (used by the in-app updater)
  MediaRemote-windows.zip             identical copy with a stable name (permanent "latest" download URL)
  SHA256SUMS.txt                      checksums of both
  release-notes.md                    this version's section of CHANGELOG.md

Usage: python scripts/build_release.py [--tag vX.Y.Z]   (run `npm run build` in frontend/ first)
"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'__version__ = "([^"]+)"', (ROOT / "backend/media_remote/__init__.py").read_text()).group(1)
TOP_FILES = [
    "README.md",
    "CHANGELOG.md",
    "install.bat",
    "start.bat",
    "start-background.bat",
    "stop.bat",
    "scripts/install.ps1",
]
BACKEND_FILES = ["backend/requirements.txt", "backend/pyproject.toml"]
CRLF_SUFFIXES = {".bat", ".ps1"}
STABLE_NAME = "MediaRemote-windows.zip"


def release_notes(version: str) -> str:
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    m = re.search(rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m or not m[1].strip():
        raise SystemExit(f"CHANGELOG.md has no section for {version}")
    return m[1].strip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", help="fail unless the tag equals v<app version>")
    args = parser.parse_args()
    if args.tag and args.tag != f"v{VERSION}":
        print(f"Tag {args.tag} does not match app version {VERSION}", file=sys.stderr)
        return 1
    if not (ROOT / "backend/media_remote/static/index.html").exists():
        print("Frontend not built: run `npm run build` in frontend/ first.", file=sys.stderr)
        return 1
    notes = release_notes(VERSION)

    files = [ROOT / f for f in TOP_FILES + BACKEND_FILES]
    files += [
        p
        for p in sorted((ROOT / "backend/media_remote").rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    ]
    dist = ROOT / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    versioned = dist / f"MediaRemote-{VERSION}-windows.zip"
    with zipfile.ZipFile(versioned, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            data = path.read_bytes()
            if path.suffix in CRLF_SUFFIXES:  # cmd.exe needs CRLF for labels/goto
                data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            info = zipfile.ZipInfo(f"MediaRemote/{path.relative_to(ROOT).as_posix()}", (2020, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, data)
    shutil.copyfile(versioned, dist / STABLE_NAME)
    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in (versioned, dist / STABLE_NAME))
    (dist / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    (dist / "release-notes.md").write_text(notes, encoding="utf-8")
    print(f"Built {versioned.name} ({versioned.stat().st_size // 1024} KB, {len(files)} files)")
    print(sums, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
