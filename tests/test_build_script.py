from __future__ import annotations

from scripts.build import _normalize_arch


def test_normalize_architecture_names() -> None:
    assert _normalize_arch("AMD64") == "x64"
    assert _normalize_arch("x86_64") == "x64"
    assert _normalize_arch("arm64") == "arm64"
    assert _normalize_arch("aarch64") == "arm64"
    assert _normalize_arch("i386") == "x86"
    assert _normalize_arch("riscv 64") == "riscv_64"

