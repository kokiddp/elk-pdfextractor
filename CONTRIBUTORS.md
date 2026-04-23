# Contributors

Thanks to everyone who improves ELK PDF Extractor.

## Maintainers

- ELK PDF Extractor contributors

## How to Contribute

1. Open an issue or pull request with a focused change.
2. Keep runtime dependencies minimal; the app must stay standalone after packaging.
3. Run the tests before submitting:

```bash
python -m pytest
python -m elk_pdfextractor --self-test
```

4. For packaging changes, run:

```bash
python scripts/build.py
```

## Contribution Guidelines

- Keep GUI changes native Tkinter unless there is a strong reason to change the stack.
- Keep conversion behavior covered by tests.
- Do not require users to install external PDF tools.
- Keep runtime dependencies available as binary wheels for all supported OS/CPU targets.
- Avoid committing generated virtualenvs, caches, or build work directories.
- Document user-visible behavior in `README.md`.

## Recognition

Contributors are recognized through Git history and release notes.
