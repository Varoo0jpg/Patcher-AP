"""Tests for the read-only UnityCN probe heuristics."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
import hashlib
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from probe_unitycn_bundle import _bundle_structure_summary, _looks_text_like  # noqa: E402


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



class BundleStructureSummaryTests(unittest.TestCase):
    def test_reports_trailing_data_fingerprint_and_internal_totals(self):
        source = b"HEADER" + b"BLOCKDATA" + b"TRAILER"
        bundle = SimpleNamespace(
            src=source,
            base_off=0,
            fsize=len(b"HEADER") + len(b"BLOCKDATA"),
            data_start=len(b"HEADER"),
            blocks=[
                SimpleNamespace(c_size=9, u_size=20, file_offset=6),
            ],
            dirs=[
                SimpleNamespace(offset=0, size=20),
            ],
        )
        summary = _bundle_structure_summary(bundle, len(source))
        self.assertEqual(summary["blocks_compressed_bytes_total"], 9)
        self.assertEqual(summary["blocks_decompressed_bytes_total"], 20)
        self.assertEqual(summary["declared_size_minus_block_bytes"], 6)
        self.assertEqual(summary["trailing_data"]["size_bytes"], 7)
        self.assertEqual(
            summary["trailing_data"]["sha256"],
            hashlib.sha256(b"TRAILER").hexdigest(),
        )
        self.assertEqual(summary["trailing_data"]["preview_hex"], b"TRAILER".hex())
        self.assertTrue(summary["directory_ranges_within_decompressed_blocks"])


if __name__ == "__main__":
    unittest.main()
