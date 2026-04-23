# ELK PDF Extractor

A desktop tool for rendering PDF pages to standalone image files. The GUI lets users select one or more PDFs, choose the output folder, pick the image format, and render either the first page or every page.

## Features

- Select multiple PDF files in one run.
- Output formats: JPEG, WebP, PNG, and TIFF.
- Render the first page only or all pages.
- Configurable DPI and JPEG/WebP quality.
- Standalone executable builds with no external PDF renderer required.
- Runs natively on Windows, macOS, and Linux when built on the target OS/CPU.

## Development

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

## Build Standalone Executables

PyInstaller does not cross-compile. Build once on each target platform and architecture:

- Windows x64: run the build using x64 Python on Windows.
- Windows ARM64: run the build using ARM64 Python on Windows.
- macOS Intel: run the build using x86_64 Python on an Intel Mac.
- macOS Apple Silicon: run the build using arm64 Python on an Apple Silicon Mac.
- Linux x64: run the build using x86_64 Python on Linux.
- Linux ARM64: run the build using aarch64 Python on Linux.

```bash
python scripts/build.py
```

Outputs are written under `dist/<platform>-<arch>/`. Windows and Linux produce a standalone executable; macOS produces a standalone `.app` bundle.

The executable bundles Python, Tk/Tcl, PyMuPDF, Pillow, and their packaged native libraries. Users do not need to install Python, Poppler, Ghostscript, MuPDF, or Pillow separately.

## GitHub Actions Builds

The workflow in `.github/workflows/build.yml` builds native artifacts for:

- Linux x64 and ARM64.
- Windows x64 and ARM64.
- macOS Intel and Apple Silicon.

Each job runs the conversion self-test before packaging and runs the packaged executable self-test after packaging.

The workflow runs on pull requests, manual dispatch, and every push to `master`.

## Tests

```bash
python -m pytest
python -m elk_pdfextractor --self-test
```

## Smoke Test

```bash
python scripts/smoke_test.py
```

The smoke test creates a temporary two-page PDF and verifies conversion to JPEG, WebP, PNG, and TIFF.
