from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def create_sample_pdf(pdf_path: Path, pages: int = 2) -> None:
    """Create a small deterministic PDF used by tests and packaged self-tests."""

    if pages < 1:
        raise ValueError("Sample PDF must contain at least one page.")

    images = [_create_page_image(page_number) for page_number in range(1, pages + 1)]
    images[0].save(pdf_path, "PDF", save_all=True, append_images=images[1:])


def _create_page_image(page_number: int) -> Image.Image:
    image = Image.new("RGB", (320, 220), "#ffffff")
    draw = ImageDraw.Draw(image)
    draw.rectangle((24, 24, 296, 196), outline=(26, 88, 168), width=2)
    draw.text(
        (48, 96),
        f"ELK PDF Extractor page {page_number}",
        fill=(12, 18, 32),
    )
    return image
