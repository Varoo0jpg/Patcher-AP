"""Tests for the read-only UnityCN probe heuristics."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from probe_unitycn_bundle import _looks_text_like  # noqa: E402


class TextHeuristicTests(unittest.TestCase):
    def test_ascii_text(self):
        self.assertEqual(_looks_text_like(b"Readable ASCII text " * 20), "mostly-ascii-printable")

    def test_utf16le_text(self):
        data = ("This is ordinary UTF-16LE text. " * 20).encode("utf-16-le")
        self.assertEqual(_looks_text_like(data), "possibly-utf16le")

    def test_zero_filled_binary_is_not_misclassified_as_utf16(self):
        self.assertEqual(_looks_text_like(bytes(256)), "binary-or-structured-data")

    def test_binary_data_with_null_bytes_is_not_text(self):
        data = (b"\x00\x01\x00\x02" * 512)
        self.assertEqual(_looks_text_like(data), "binary-or-structured-data")


if __name__ == "__main__":
    unittest.main()
