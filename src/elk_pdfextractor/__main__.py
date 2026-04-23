from __future__ import annotations

import argparse
from collections.abc import Sequence

from elk_pdfextractor import __version__


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render PDF pages to image files.")
    parser.add_argument("--version", action="store_true", help="Print the application version and exit.")
    parser.add_argument("--self-test", action="store_true", help="Run a packaged conversion smoke test and exit.")
    args = parser.parse_args(argv)

    if args.version:
        print(f"ELK PDF Extractor {__version__}")
        return 0

    if args.self_test:
        from elk_pdfextractor.self_test import run_self_test

        run_self_test()
        return 0

    from elk_pdfextractor.gui import main as gui_main

    gui_main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
