from __future__ import annotations

from elk_pdfextractor.self_test import run_self_test


def main() -> int:
    run_self_test()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
