# Agent Instructions

This repository contains a native desktop PDF-to-image exporter.

## Priorities

- Keep the app standalone after packaging.
- Preserve native Windows, Linux, and macOS compatibility.
- Avoid new runtime dependencies unless they are necessary and package cleanly with PyInstaller.
- Use pypdfium2/PDFium for PDF rendering because it has native wheels for the workflow target matrix, including Windows ARM64.
- Do not replace PDFium with a renderer that lacks binary wheels for Windows x64, Windows ARM64, Linux x64, Linux ARM64, macOS Intel, and macOS Apple Silicon.
- Keep PDF rendering in `src/elk_pdfextractor/converter.py`.
- Keep GUI behavior in `src/elk_pdfextractor/gui.py`.
- Keep reusable test fixtures in `src/elk_pdfextractor/sample_pdf.py`.

## Commands

Set up the project:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m pip install -e .
```

CI installs dependencies with:

```bash
python -m pip install --only-binary=:all: -r requirements-dev.txt
python -m pip install --no-deps -e .
```

Keep this behavior unless there is a deliberate decision to allow native source builds on runners.

Run tests:

```bash
python -m pytest
python -m elk_pdfextractor --self-test
```

Build the local platform executable:

```bash
python scripts/build.py
```

Verify a packaged executable:

```bash
./dist/linux-x64/ELK-PDF-Extractor --self-test
```

Adjust the path for non-Linux targets.

## Editing Guidance

- Use `apply_patch` or normal source edits; do not edit generated egg-info files.
- Do not commit `.venv`, `.pytest_cache`, `build`, `__pycache__`, or generated egg-info directories.
- Keep `dist` artifacts only when the task explicitly asks for packaged output.
- Add or update tests for conversion behavior, output naming, CLI behavior, and build helper changes.
- Do not rely on a GUI display server in automated tests.
- If GUI changes affect conversion options, verify that `ConversionOptions` construction still matches the converter API.
- When changing dependencies, verify wheel availability for the full GitHub Actions matrix before updating CI.

## Release Notes Checklist

- Tests pass.
- `python -m elk_pdfextractor --self-test` passes.
- Packaged executable self-test passes on the target platform.
- README describes any user-visible option changes.
- GitHub Actions workflow still builds on `master`.
- Workflow actions remain Node 24-compatible.
