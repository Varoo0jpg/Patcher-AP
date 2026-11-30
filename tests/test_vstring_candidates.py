"""Synthetic tests for the read-only VStringPool candidate probe."""
from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from probe_vstring_candidates import probe_file, scan_directory, xor_mmap  # noqa: E402

KEY = bytes((i * 13 + 7) & 0xFF for i in range(4096))


def encode(data: bytes, offset: int) -> bytes:
    return xor_mmap(data, offset, KEY)


def build_candidate() -> bytes:
    file_size = 5090
    section_offset = 5000
    count = 2
    data_start = section_offset + 20 + count * 4
    data = bytearray(file_size)
    header = struct.pack("<II", section_offset - 4120, 4120) + bytes(16)
    data[4120:4144] = encode(header, 4120)

    strings = [(data_start, b"hello"), (data_start + 9, b"world")]
    section = bytearray(file_size - section_offset)
    struct.pack_into("<IIIII", section, 0, len(section), section_offset, section_offset + 20, data_start, count)
    for index, (absolute_offset, value) in enumerate(strings):
        struct.pack_into("<I", section, 20 + index * 4, absolute_offset)
        relative = absolute_offset - section_offset
        struct.pack_into("<i", section, relative, len(value))
        section[relative + 4:relative + 4 + len(value)] = value
    data[section_offset:] = encode(bytes(section), section_offset)
    return bytes(data)


class VStringCandidateTests(unittest.TestCase):
    def test_valid_reference_layout_is_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "valid.r"
            path.write_bytes(build_candidate())
            result = probe_file(path, KEY)
        self.assertEqual(result["classification"], "RUZA_LAYOUT_CANDIDATE")
        self.assertEqual(result["string_section"]["entry_count"], 2)
        self.assertEqual(len(result["sampled_entries"]), 2)

    def test_wrong_mmap_key_does_not_match(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong.r"
            path.write_bytes(build_candidate())
            result = probe_file(path, bytes(4096))
        self.assertEqual(result["classification"], "NO_MATCH")

    def test_short_file_is_not_candidate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "short.r"
            path.write_bytes(b"x" * 100)
            result = probe_file(path, KEY)
        self.assertEqual(result["reason"], "file_too_small_for_reference_header")

    def test_corrupt_sampled_string_offset_is_rejected(self):
        raw = bytearray(build_candidate())
        entry_position = 5000 + 20
        raw[entry_position:entry_position + 4] = encode(struct.pack("<I", 999999), entry_position)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "corrupt.r"
            path.write_bytes(raw)
            result = probe_file(path, KEY)
        self.assertEqual(result["classification"], "NO_MATCH")
        self.assertEqual(result["reason"], "sampled_string_offsets_failed_validation")

    def test_directory_scan_reports_empty_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = scan_directory(Path(directory), KEY)
        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(result["file_count"], 0)
        self.assertEqual(result["candidate_count"], 0)


if __name__ == "__main__":
    unittest.main()
