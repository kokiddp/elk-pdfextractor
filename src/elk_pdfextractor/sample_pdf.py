from __future__ import annotations

from pathlib import Path

import fitz


def create_sample_pdf(pdf_path: Path, pages: int = 2) -> None:
    """Create a small deterministic PDF used by tests and packaged self-tests."""

    document = fitz.open()
    try:
        for page_number in range(1, pages + 1):
            page = document.new_page(width=320, height=220)
            page.draw_rect(fitz.Rect(24, 24, 296, 196), color=(0.1, 0.35, 0.7), width=2)
            page.insert_text(
                fitz.Point(48, 96),
                f"ELK PDF Extractor page {page_number}",
                fontsize=18,
                color=(0.05, 0.05, 0.05),
            )
        document.save(pdf_path)
    finally:
        document.close()

