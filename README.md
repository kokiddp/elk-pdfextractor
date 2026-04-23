# ELK PDF Extractor

ELK PDF Extractor is a native desktop tool for rendering PDF pages into image files. It is designed for people who need predictable one-image-per-page exports without installing Poppler, Ghostscript, Python, or other system-level PDF tools on the end-user machine.

The app uses Tkinter for the GUI, pypdfium2/PDFium for PDF rendering, Pillow for image encoding, and PyInstaller for standalone builds. PDFium is used because it ships binary wheels for every CI target in this project, including Windows ARM64.

## Features

- Select one or more PDF files in a single batch.
- See page counts and estimated image output count before conversion.
- Export all pages or only the first page from each PDF.
- Output JPEG, WebP, PNG, or TIFF.
- Configure render DPI from 72 to 600.
- Configure JPEG/WebP quality.
- Choose an output folder.
- Keep existing files or overwrite them.
- View conversion progress and output paths in the results log.
- Build standalone executables for Windows, Linux, and macOS.

## GUI

The main window has three working areas:

- Files: selected PDFs with page count and parent folder.
- Options: output folder, page mode, format, DPI, quality, and overwrite behavior.
- Results: progress, status, and generated output paths.

Keyboard shortcuts are also available:

- `Ctrl+O`: add PDF files.
- `Delete`: remove selected PDFs from the file table.
- `Ctrl+Enter`: start conversion.

## Output Behavior

Each rendered page is written as a separate image:

```text
<pdf-name>_page_001.jpg
<pdf-name>_page_002.jpg
<pdf-name>_page_003.jpg
```

Unsafe filename characters are replaced with underscores. If overwrite is disabled and a file already exists, the app appends a numeric suffix:

```text
report_page_001_2.jpg
```

## Supported Formats

| Format | Extension | Quality Option | Notes |
| --- | --- | --- | --- |
| JPEG | `.jpg` | Yes | Good default for scans, photos, and general sharing. |
| WebP | `.webp` | Yes | Smaller files in many cases; support depends on the viewer. |
| PNG | `.png` | No | Lossless output; larger files for scanned documents. |
| TIFF | `.tiff` | No | Useful for document workflows that expect TIFF. |

## Development Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip install -e .
python -m elk_pdfextractor
```

On Windows, activate the virtual environment with:

```powershell
.\.venv\Scripts\Activate.ps1
```

Then run the same `pip` and `python -m elk_pdfextractor` commands.

## Tests

Run the full test suite:

```bash
python -m pytest
```

Run the packaged conversion self-test without launching the GUI:

```bash
python -m elk_pdfextractor --self-test
```

Run the smoke-test wrapper:

```bash
python scripts/smoke_test.py
```

The tests create temporary PDFs and verify page counting, rendering, output naming, overwrite behavior, cancellation, CLI behavior, and build helper behavior.

## Build Standalone Executables

Install dependencies, then build:

```bash
python scripts/build.py
```

Outputs are written under:

```text
dist/<platform>-<arch>/
```

Windows and Linux builds produce a standalone executable. macOS builds produce a standalone `.app` bundle.

The executable bundles Python, Tk/Tcl, pypdfium2/PDFium, Pillow, and packaged native libraries. End users do not need Python, Poppler, Ghostscript, PDFium, or Pillow installed separately.

## Platform Builds

PyInstaller does not cross-compile. Build on each target OS and CPU architecture:

| Target | Build Environment |
| --- | --- |
| Windows x64 | x64 Python on Windows |
| Windows ARM64 | ARM64 Python on Windows |
| Linux x64 | x86_64 Python on Linux |
| Linux ARM64 | aarch64 Python on Linux |
| macOS Intel | x86_64 Python on an Intel Mac |
| macOS Apple Silicon | arm64 Python on an Apple Silicon Mac |

The GitHub Actions workflow builds these native artifacts automatically.

Dependency installation in CI uses `--only-binary=:all:`. This prevents accidental native source builds on runners and makes missing wheel support fail clearly during dependency installation.

## GitHub Actions

The workflow in `.github/workflows/build.yml` runs on:

- Pull requests.
- Manual workflow dispatch.
- Every push to `master`.

Each matrix job:

1. Installs dependencies.
2. Runs `python -m pytest`.
3. Runs `python -m elk_pdfextractor --self-test`.
4. Builds the standalone artifact.
5. Runs the packaged executable self-test.
6. Uploads the resulting artifact.

The workflow opts JavaScript actions into Node.js 24 and uses Node 24-compatible official actions.

## Project Layout

```text
src/elk_pdfextractor/
  __main__.py       CLI entry point and GUI launcher
  converter.py      PDF rendering and image encoding
  gui.py            Tkinter desktop app
  sample_pdf.py     deterministic PDF fixture helper
  self_test.py      packaged conversion self-test

scripts/
  build.py          PyInstaller build wrapper
  smoke_test.py     self-test wrapper

tests/
  test_converter.py
  test_cli.py
  test_build_script.py
```

## Troubleshooting

If the GUI does not open on Linux, confirm that a display server is available. Headless environments such as CI containers or some WSL sessions can still run tests and `--self-test`, but they cannot show the Tkinter window.

If a PDF is skipped when adding files, it is likely unreadable by the bundled PDF renderer, encrypted, damaged, or not actually a PDF.

If output files are larger than expected, reduce DPI or use JPEG/WebP instead of PNG/TIFF.

If dependency installation fails on CI with a source-build error, check that every runtime package still has wheels for Windows x64, Windows ARM64, Linux x64, Linux ARM64, macOS Intel, and macOS Apple Silicon. The project intentionally avoids packages that require native compilation in CI.

## Contributing

See [CONTRIBUTORS.md](CONTRIBUTORS.md) and [AGENTS.md](AGENTS.md).

## License

MIT. See [LICENSE.md](LICENSE.md).
