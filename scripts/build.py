#!/usr/bin/env python3
"""Single-resume build entrypoint.

Builds the current resume in latestresume/ plus the generic template,
auto-detecting an optional headshot for the final PDF.

Flow: latestresume/ holds ONLY the current resume. When it is superseded,
move the old version to "My resumes - old/" for reference and put the new
version in latestresume/.

Photo convention (shared by all targets):
    assets/photo.jpg | assets/photo.jpeg | assets/photo.png
    - First file found (in that order) is embedded top-right.
    - No photo -> headers fall back to a clean centered layout.

Usage (from repo root):
    python3 scripts/build.py              # current resume (default)
    python3 scripts/build.py --template   # generic public template (smoke test)
    python3 scripts/build.py --all        # everything

The current resume goes to output/pdf/. The generic template goes to
output/pdf/template/ so it cannot replace a current resume with the same name.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output" / "pdf"

PHOTO_CANDIDATES = ["assets/photo.jpg", "assets/photo.jpeg", "assets/photo.png"]

RESUME_DIR = ROOT / "latestresume"
TEMPLATE = ROOT / "templates" / "resume.tex"


def find_resume() -> Path | None:
    """Return the current resume: the one .tex file in latestresume/, if any."""
    candidates = sorted(path for path in RESUME_DIR.glob("*.tex") if path.is_file())
    if len(candidates) > 1:
        names = ", ".join(p.name for p in candidates)
        raise SystemExit(f"latestresume/ should hold only the current resume, found: {names}")
    return candidates[0] if candidates else None


def find_photo() -> Path | None:
    for candidate in PHOTO_CANDIDATES:
        p = ROOT / candidate
        if p.is_file():
            return p
    return None


def run(cmd: list[str]) -> None:
    print(f"+ {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(f"Command failed ({result.returncode}): {' '.join(cmd)}")


def build_tex(name: str, tex: Path) -> Path:
    if not tex.is_file():
        raise SystemExit(f"Missing source: {tex}")
    if shutil.which("tectonic") is None:
        raise SystemExit("tectonic not found on PATH. Install it: https://tectonic-typesetting.github.io/")

    # Tectonic names the PDF from the source stem. The generic template
    # and the suggested personal source are both named resume.tex.
    output_dir = OUTPUT_DIR / "template" if name == "template" else OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    photo = find_photo()
    print(f"[{name}] photo: {photo.relative_to(ROOT) if photo else 'none (centered header)'}")

    run(["tectonic", "-o", str(output_dir), str(tex)])
    pdf = output_dir / (tex.stem + ".pdf")
    if not pdf.is_file():
        raise SystemExit(f"Expected output missing: {pdf}")
    print(f"[{name}] wrote {pdf.relative_to(ROOT)} ({pdf.stat().st_size // 1024} KiB)")
    return pdf


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--resume", action="store_true", help="Build the current resume (default)")
    group.add_argument("--template", action="store_true", help="Build the generic template")
    group.add_argument("--all", action="store_true", help="Build everything")
    args = parser.parse_args()

    if args.template:
        build_tex("template", TEMPLATE)
        return

    resume = find_resume()
    if args.all:
        if resume:
            build_tex("resume", resume)
        else:
            print("[resume] skipped: no .tex file in latestresume/")
        build_tex("template", TEMPLATE)
    elif resume:
        build_tex("resume", resume)
    else:
        raise SystemExit(
            "No resume found: latestresume/ has no .tex file. Start one with\n"
            "  mkdir -p latestresume && cp -n templates/resume.tex latestresume/resume.tex\n"
            "or build only the template with --template."
        )


if __name__ == "__main__":
    main()
