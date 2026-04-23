from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

import pypdfium2 as pdfium
from PIL import Image


ProgressCallback = Callable[[str, int, int], None]
CancelCallback = Callable[[], bool]


@dataclass(frozen=True)
class ImageFormat:
    key: str
    label: str
    extension: str
    pillow_format: str
    supports_quality: bool = False


SUPPORTED_FORMATS: dict[str, ImageFormat] = {
    "jpeg": ImageFormat("jpeg", "JPEG (.jpg)", ".jpg", "JPEG", True),
    "webp": ImageFormat("webp", "WebP (.webp)", ".webp", "WEBP", True),
    "png": ImageFormat("png", "PNG (.png)", ".png", "PNG"),
    "tiff": ImageFormat("tiff", "TIFF (.tiff)", ".tiff", "TIFF"),
}


@dataclass(frozen=True)
class ConversionOptions:
    output_dir: Path
    output_format: str = "jpeg"
    first_page_only: bool = False
    dpi: int = 200
    quality: int = 90
    overwrite: bool = False


@dataclass(frozen=True)
class PageOutput:
    pdf_path: Path
    page_number: int
    output_path: Path


@dataclass
class ConversionSummary:
    outputs: list[PageOutput] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    cancelled: bool = False


def convert_pdfs(
    pdf_paths: Iterable[Path | str],
    options: ConversionOptions,
    progress: ProgressCallback | None = None,
    should_cancel: CancelCallback | None = None,
) -> ConversionSummary:
    """Render selected PDF pages to images and return output paths/errors."""

    paths = [Path(path).expanduser().resolve() for path in pdf_paths]
    summary = ConversionSummary()
    image_format = _get_image_format(options.output_format)
    output_dir = Path(options.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    page_counts = _collect_page_counts(paths, options.first_page_only, summary)
    total_pages = sum(page_counts.values())
    completed = 0

    for pdf_path in paths:
        if _cancel_requested(should_cancel):
            summary.cancelled = True
            return summary

        pages_to_render = page_counts.get(pdf_path)
        if not pages_to_render:
            continue

        try:
            document = pdfium.PdfDocument(str(pdf_path))
            try:
                page_indexes = [0] if options.first_page_only else range(len(document))
                for page_index in page_indexes:
                    if _cancel_requested(should_cancel):
                        summary.cancelled = True
                        return summary

                    message = f"Rendering {pdf_path.name} page {page_index + 1}"
                    if progress:
                        progress(message, completed, total_pages)

                    try:
                        output_path = _render_page(
                            document=document,
                            pdf_path=pdf_path,
                            page_index=page_index,
                            output_dir=output_dir,
                            image_format=image_format,
                            dpi=options.dpi,
                            quality=options.quality,
                            overwrite=options.overwrite,
                        )
                    except Exception as exc:  # noqa: BLE001 - keep converting other pages/files.
                        summary.errors.append(
                            f"{pdf_path.name} page {page_index + 1}: {exc}"
                        )
                    else:
                        summary.outputs.append(
                            PageOutput(
                                pdf_path=pdf_path,
                                page_number=page_index + 1,
                                output_path=output_path,
                            )
                        )
                    finally:
                        completed += 1
                        if progress:
                            progress(message, completed, total_pages)
            finally:
                document.close()
        except Exception as exc:  # noqa: BLE001 - report and keep processing.
            summary.errors.append(f"{pdf_path.name}: {exc}")

    return summary


def get_pdf_page_count(pdf_path: Path | str) -> int:
    """Return the number of pages in a readable PDF."""

    document = pdfium.PdfDocument(str(Path(pdf_path).expanduser().resolve()))
    try:
        return len(document)
    finally:
        document.close()


def _collect_page_counts(
    pdf_paths: list[Path],
    first_page_only: bool,
    summary: ConversionSummary,
) -> dict[Path, int]:
    counts: dict[Path, int] = {}

    for pdf_path in pdf_paths:
        if not pdf_path.exists():
            summary.errors.append(f"{pdf_path}: file does not exist")
            continue
        if not pdf_path.is_file():
            summary.errors.append(f"{pdf_path}: not a file")
            continue

        try:
            page_count = get_pdf_page_count(pdf_path)
            if page_count < 1:
                summary.errors.append(f"{pdf_path.name}: no pages found")
                continue
            counts[pdf_path] = 1 if first_page_only else page_count
        except Exception as exc:  # noqa: BLE001 - invalid/encrypted PDFs are user input.
            summary.errors.append(f"{pdf_path.name}: {exc}")

    return counts


def _render_page(
    document: pdfium.PdfDocument,
    pdf_path: Path,
    page_index: int,
    output_dir: Path,
    image_format: ImageFormat,
    dpi: int,
    quality: int,
    overwrite: bool,
) -> Path:
    dpi = _clamp(dpi, 72, 600)
    quality = _clamp(quality, 1, 100)
    page = document[page_index]
    try:
        bitmap = page.render(scale=dpi / 72)
        try:
            image = bitmap.to_pil()
        finally:
            bitmap.close()
    finally:
        page.close()

    if image.mode != "RGB":
        image = image.convert("RGB")

    output_path = _build_output_path(
        output_dir=output_dir,
        pdf_path=pdf_path,
        page_number=page_index + 1,
        extension=image_format.extension,
        overwrite=overwrite,
    )
    _save_image(image, output_path, image_format, quality)
    return output_path


def _save_image(
    image: Image.Image,
    output_path: Path,
    image_format: ImageFormat,
    quality: int,
) -> None:
    save_options: dict[str, object] = {}

    if image_format.key == "jpeg":
        save_options.update({"quality": quality, "optimize": True, "progressive": True})
    elif image_format.key == "webp":
        save_options.update({"quality": quality, "method": 6})
    elif image_format.key == "png":
        save_options.update({"optimize": True})
    elif image_format.key == "tiff":
        save_options.update({"compression": "tiff_deflate"})

    image.save(output_path, image_format.pillow_format, **save_options)


def _build_output_path(
    output_dir: Path,
    pdf_path: Path,
    page_number: int,
    extension: str,
    overwrite: bool,
) -> Path:
    base_name = f"{_safe_stem(pdf_path.stem)}_page_{page_number:03d}"
    output_path = output_dir / f"{base_name}{extension}"

    if overwrite or not output_path.exists():
        return output_path

    suffix = 2
    while True:
        candidate = output_dir / f"{base_name}_{suffix}{extension}"
        if not candidate.exists():
            return candidate
        suffix += 1


def _safe_stem(stem: str) -> str:
    cleaned = "".join(char if char.isalnum() or char in "._-" else "_" for char in stem)
    return cleaned.strip("._-") or "document"


def _get_image_format(output_format: str) -> ImageFormat:
    try:
        return SUPPORTED_FORMATS[output_format]
    except KeyError as exc:
        supported = ", ".join(sorted(SUPPORTED_FORMATS))
        raise ValueError(f"Unsupported output format '{output_format}'. Use: {supported}") from exc


def _clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, int(value)))


def _cancel_requested(should_cancel: CancelCallback | None) -> bool:
    return bool(should_cancel and should_cancel())
