from __future__ import annotations

import tempfile
from pathlib import Path

import fitz
from PIL import Image

from .converter import ConversionOptions, SUPPORTED_FORMATS, convert_pdfs


def run_self_test() -> None:
    with tempfile.TemporaryDirectory() as temp_dir_name:
        temp_dir = Path(temp_dir_name)
        pdf_path = temp_dir / "sample.pdf"
        _create_sample_pdf(pdf_path)

        for format_key in SUPPORTED_FORMATS:
            output_dir = temp_dir / format_key
            summary = convert_pdfs(
                [pdf_path],
                ConversionOptions(
                    output_dir=output_dir,
                    output_format=format_key,
                    first_page_only=False,
                    dpi=96,
                    quality=82,
                    overwrite=True,
                ),
            )
            if summary.cancelled:
                raise AssertionError(f"{format_key}: conversion was cancelled")
            if summary.errors:
                raise AssertionError(f"{format_key}: {summary.errors}")
            if len(summary.outputs) != 2:
                raise AssertionError(f"{format_key}: expected 2 outputs, got {len(summary.outputs)}")

            for output in summary.outputs:
                if not output.output_path.exists():
                    raise AssertionError(f"{format_key}: missing {output.output_path}")
                with Image.open(output.output_path) as image:
                    image.verify()

    print("Self-test passed.")


def _create_sample_pdf(pdf_path: Path) -> None:
    document = fitz.open()
    for page_number in range(1, 3):
        page = document.new_page(width=320, height=220)
        page.draw_rect(fitz.Rect(24, 24, 296, 196), color=(0.1, 0.35, 0.7), width=2)
        page.insert_text(
            fitz.Point(48, 96),
            f"ELK PDF Extractor page {page_number}",
            fontsize=18,
            color=(0.05, 0.05, 0.05),
        )
    document.save(pdf_path)
    document.close()

