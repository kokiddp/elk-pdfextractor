from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

from elk_pdfextractor.converter import ConversionOptions, convert_pdfs, get_pdf_page_count
from elk_pdfextractor.sample_pdf import create_sample_pdf


def test_convert_all_pages_to_jpeg(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    output_dir = tmp_path / "out"
    progress_events: list[tuple[str, int, int]] = []
    create_sample_pdf(pdf_path, pages=3)

    summary = convert_pdfs(
        [pdf_path],
        ConversionOptions(output_dir=output_dir, output_format="jpeg", dpi=72, overwrite=True),
        progress=lambda message, completed, total: progress_events.append((message, completed, total)),
    )

    assert not summary.cancelled
    assert summary.errors == []
    assert [output.page_number for output in summary.outputs] == [1, 2, 3]
    assert [output.output_path.name for output in summary.outputs] == [
        "sample_page_001.jpg",
        "sample_page_002.jpg",
        "sample_page_003.jpg",
    ]
    assert progress_events[0][1:] == (0, 3)
    assert progress_events[-1][1:] == (3, 3)

    for output in summary.outputs:
        with Image.open(output.output_path) as image:
            assert image.format == "JPEG"
            assert image.size == (320, 220)


def test_get_pdf_page_count(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path, pages=5)

    assert get_pdf_page_count(pdf_path) == 5


def test_convert_first_page_only_to_webp(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path, pages=4)

    summary = convert_pdfs(
        [pdf_path],
        ConversionOptions(
            output_dir=tmp_path / "out",
            output_format="webp",
            first_page_only=True,
            dpi=96,
            quality=75,
        ),
    )

    assert summary.errors == []
    assert len(summary.outputs) == 1
    output = summary.outputs[0]
    assert output.page_number == 1
    assert output.output_path.suffix == ".webp"
    with Image.open(output.output_path) as image:
        assert image.format == "WEBP"


def test_existing_file_gets_numbered_when_not_overwriting(tmp_path: Path) -> None:
    pdf_path = tmp_path / "customer report!.pdf"
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    create_sample_pdf(pdf_path, pages=1)
    existing = output_dir / "customer_report_page_001.png"
    existing.write_bytes(b"existing")

    summary = convert_pdfs(
        [pdf_path],
        ConversionOptions(output_dir=output_dir, output_format="png", overwrite=False),
    )

    assert summary.errors == []
    assert summary.outputs[0].output_path.name == "customer_report_page_001_2.png"
    assert existing.read_bytes() == b"existing"


def test_existing_file_is_replaced_when_overwriting(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    output_dir = tmp_path / "out"
    output_dir.mkdir()
    create_sample_pdf(pdf_path, pages=1)
    existing = output_dir / "sample_page_001.jpg"
    existing.write_bytes(b"existing")

    summary = convert_pdfs(
        [pdf_path],
        ConversionOptions(output_dir=output_dir, output_format="jpeg", overwrite=True),
    )

    assert summary.errors == []
    assert summary.outputs[0].output_path == existing
    with Image.open(existing) as image:
        assert image.format == "JPEG"


def test_missing_file_reports_error_and_continues(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    missing_path = tmp_path / "missing.pdf"
    create_sample_pdf(pdf_path, pages=1)

    summary = convert_pdfs(
        [missing_path, pdf_path],
        ConversionOptions(output_dir=tmp_path / "out", output_format="tiff"),
    )

    assert len(summary.outputs) == 1
    assert len(summary.errors) == 1
    assert "file does not exist" in summary.errors[0]
    with Image.open(summary.outputs[0].output_path) as image:
        assert image.format == "TIFF"


def test_invalid_format_raises_clear_error(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path, pages=1)

    with pytest.raises(ValueError, match="Unsupported output format 'gif'"):
        convert_pdfs(
            [pdf_path],
            ConversionOptions(output_dir=tmp_path / "out", output_format="gif"),
        )


def test_cancel_before_rendering_returns_cancelled_summary(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    create_sample_pdf(pdf_path, pages=2)

    summary = convert_pdfs(
        [pdf_path],
        ConversionOptions(output_dir=tmp_path / "out"),
        should_cancel=lambda: True,
    )

    assert summary.cancelled
    assert summary.outputs == []
    assert summary.errors == []
