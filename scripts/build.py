from __future__ import annotations

import platform
import sys
from pathlib import Path


APP_NAME = "ELK-PDF-Extractor"


def main() -> int:
    try:
        import PyInstaller.__main__
    except ImportError:
        print("PyInstaller is not installed. Run: python -m pip install -r requirements.txt", file=sys.stderr)
        return 1

    root = Path(__file__).resolve().parents[1]
    system = platform.system().lower() or "unknown"
    arch = _normalize_arch(platform.machine())
    build_name = f"{system}-{arch}"

    PyInstaller.__main__.run(
        [
            "--name",
            APP_NAME,
            "--onefile",
            "--windowed",
            "--clean",
            "--noconfirm",
            "--paths",
            str(root / "src"),
            "--distpath",
            str(root / "dist" / build_name),
            "--workpath",
            str(root / "build" / build_name),
            "--specpath",
            str(root / "build" / "spec"),
            str(root / "src" / "elk_pdfextractor" / "__main__.py"),
        ]
    )

    print(f"Built {APP_NAME} in {root / 'dist' / build_name}")
    return 0


def _normalize_arch(machine: str) -> str:
    value = machine.lower()
    if value in {"amd64", "x86_64"}:
        return "x64"
    if value in {"aarch64", "arm64"}:
        return "arm64"
    if value in {"i386", "i686", "x86"}:
        return "x86"
    return value.replace(" ", "_") or "unknown"


if __name__ == "__main__":
    raise SystemExit(main())

