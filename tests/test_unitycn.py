"""Unit tests for src/formats/unitycn.py.

These tests use only synthetic, self-generated data. They do not
require, embed, or reference any real Azur Promilia game file. Run
with:

    python -m unittest discover -s tests -v

from the repository root.
"""
from __future__ import annotations

import random
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from formats import unitycn  # noqa: E402


KEY = unitycn.UNITYCN_KEY_HYPOTHESIS
SIG = unitycn.UNITYCN_SIG_HYPOTHESIS


def _lz4_literal_only(data: bytes) -> bytes:
    """Encode `data` as a single LZ4 literal-only sequence (no match)."""
    n = len(data)
    out = bytearray()
    if n < 15:
        out.append(n << 4)
    else:
        out.append(15 << 4)
        rem = n - 15
        while rem >= 255:
            out.append(255)
            rem -= 255
        out.append(rem)
    out.extend(data)
    return bytes(out)


def _build_synthetic_bundle():
    """Build a minimal, self-consistent UnityFS/UnityCN bundle in memory.

    Returns (bundle_bytes, payload_a, payload_b).
    """
    payload_a = b"Hello from a synthetic Azur Promilia TC bundle block!"
    payload_b = bytes(range(0, 90, 3))

    parts = []
    parts.append(b"UnityFS\x00")
    parts.append(struct.pack(">I", 7))  # version >= 7 -> 16-byte align applies
    parts.append(b"5.x.x\x00")
    parts.append(b"2021.3.1f1c1\x00")
    fsize_idx = sum(len(p) for p in parts)
    parts.append(struct.pack(">q", 0))  # patched later
    cinfo_idx = sum(len(p) for p in parts)
    parts.append(struct.pack(">I", 0))  # c_info, patched later
    parts.append(struct.pack(">I", 0))  # u_info, patched later
    parts.append(struct.pack(">I", 0))  # flags

    header_so_far = b"".join(parts)
    pad_to = (len(header_so_far) + 15) & ~15
    parts.append(b"\x00" * (pad_to - len(header_so_far)))

    info_bytes = bytes(random.Random(1).randrange(256) for _ in range(16))
    info_key = bytes(random.Random(2).randrange(256) for _ in range(16))
    sig_key = bytes(random.Random(3).randrange(256) for _ in range(16))
    sig_bytes = unitycn.xor16(unitycn.aes128_encrypt_block(KEY, sig_key), SIG)
    key_block = info_bytes + info_key + b"\x00" + sig_bytes + sig_key
    assert len(key_block) == 65
    parts.append(key_block)

    header_with_keys = b"".join(parts)
    blocks_info_off = (len(header_with_keys) + 15) & ~15
    parts.append(b"\x00" * (blocks_info_off - len(header_with_keys)))

    data_hash = bytes(16)
    block_defs = [payload_a, payload_b]
    blocks_info = bytearray()
    blocks_info += data_hash
    blocks_info += struct.pack(">I", len(block_defs))
    for p in block_defs:
        blocks_info += struct.pack(">IIH", len(p), len(p), 0)  # stored, unencrypted
    dirs = [
        ("Assets/text_table_en.txt", 0, len(payload_a)),
        ("Assets/other_asset.bin", len(payload_a), len(payload_b)),
    ]
    blocks_info += struct.pack(">I", len(dirs))
    for name, off, size in dirs:
        blocks_info += struct.pack(">qqI", off, size, 0)
        blocks_info += name.encode("utf-8") + b"\x00"

    compressed_blocks_info = _lz4_literal_only(bytes(blocks_info))
    parts.append(compressed_blocks_info)

    header_with_blocksinfo = b"".join(parts)
    data_start = (len(header_with_blocksinfo) + 15) & ~15
    parts.append(b"\x00" * (data_start - len(header_with_blocksinfo)))

    parts.append(payload_a)
    parts.append(payload_b)

    full = bytearray(b"".join(parts))
    struct.pack_into(">q", full, fsize_idx, len(full))
    struct.pack_into(">I", full, cinfo_idx, len(compressed_blocks_info))
    struct.pack_into(">I", full, cinfo_idx + 4, len(blocks_info))
    return bytes(full), payload_a, payload_b


class TestAes128(unittest.TestCase):
    def test_fips197_vector(self):
        key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        plaintext = bytes.fromhex("00112233445566778899aabbccddeeff")
        expected = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
        self.assertEqual(unitycn.aes128_encrypt_block(key, plaintext), expected)

    def test_rejects_wrong_sizes(self):
        with self.assertRaises(ValueError):
            unitycn.aes128_encrypt_block(b"short", b"0" * 16)
        with self.assertRaises(ValueError):
            unitycn.aes128_encrypt_block(b"0" * 16, b"short")


class TestLz4Decompress(unittest.TestCase):
    def test_literal_only(self):
        payload = b"Hello world!!"  # 13 bytes, fits a single nibble length
        token = (len(payload) << 4) | 0
        block = bytes([token]) + payload
        self.assertEqual(unitycn.lz4_decompress(block, len(payload)), payload)

    def test_extended_literal_length(self):
        payload = b"A" * 20
        extra = len(payload) - 15
        token = (15 << 4) | 0
        block = bytes([token, extra]) + payload
        self.assertEqual(unitycn.lz4_decompress(block, len(payload)), payload)

    def test_match_back_reference(self):
        lit = b"AB"
        token = (len(lit) << 4) | 0  # match length nibble 0 -> length 4
        offset = 2
        block = bytes([token]) + lit + bytes([offset & 0xFF, (offset >> 8) & 0xFF])
        out = unitycn.lz4_decompress(block, len(lit) + 4)
        self.assertEqual(out, b"ABABAB")

    def test_length_mismatch_raises(self):
        with self.assertRaises(ValueError):
            unitycn.lz4_decompress(bytes([0x10]) + b"A", 5)


class TestUnityCnCipher(unittest.TestCase):
    def test_decrypt_is_inverse_of_a_valid_permutation_encrypt(self):
        # The derived `index` table must be a permutation of 0..15 by
        # construction in real bundle headers. We build one directly to
        # test the substitution math independent of the AES/XOR derivation
        # (which is covered separately by TestAes128 and the end-to-end
        # bundle test below).
        cipher = unitycn.UnityCnCipher.__new__(unitycn.UnityCnCipher)
        rng = random.Random(1234)
        perm = list(range(16))
        rng.shuffle(perm)
        cipher._index = perm
        inv = [0] * 16
        for i, v in enumerate(perm):
            inv[v] = i
        cipher._inv_index = inv
        cipher._s = [rng.randrange(16) for _ in range(16)]

        def encrypt_byte(value: int, idx: int) -> int:
            r9 = cipher._r9_at(idx)
            hi = cipher._inv_index[((value >> 4) + r9) % 16]
            lo = cipher._inv_index[((value & 0xF) + r9) % 16]
            return (hi << 4) | lo

        for idx in range(0, 500, 11):
            for val in range(0, 256, 17):
                enc = encrypt_byte(val, idx)
                buf = bytearray([enc])
                dec = cipher._decrypt_byte(buf, 0, idx)
                self.assertEqual(dec, val, f"idx={idx} val={val}")


class TestUnityCnBundle(unittest.TestCase):
    def test_parse_and_read_blocks(self):
        data, payload_a, payload_b = _build_synthetic_bundle()
        bundle = unitycn.UnityCnBundle.parse(data, unitycn_key=KEY, unitycn_sig=SIG)

        self.assertEqual(bundle.unity_player_version, "5.x.x")
        self.assertEqual(bundle.unity_engine_version, "2021.3.1f1c1")
        self.assertEqual(len(bundle.blocks), 2)
        self.assertEqual(len(bundle.dirs), 2)
        self.assertEqual(bundle.dirs[0].name, "Assets/text_table_en.txt")
        self.assertEqual(bundle.dirs[1].name, "Assets/other_asset.bin")

        self.assertEqual(bundle.read_block(0), payload_a)
        self.assertEqual(bundle.read_block(1), payload_b)
        self.assertEqual(bundle.read_all(), payload_a + payload_b)


    def test_parse_and_read_bundle_at_nonzero_base_offset(self):
        data, payload_a, payload_b = _build_synthetic_bundle()
        prefix = b"unrelated-prefix-data"
        combined = prefix + data
        bundle = unitycn.UnityCnBundle.parse(
            combined,
            unitycn_key=KEY,
            unitycn_sig=SIG,
            base_off=len(prefix),
        )

        self.assertEqual(bundle.base_off, len(prefix))
        self.assertEqual(bundle.fsize, len(data))
        self.assertEqual(bundle.read_block(0), payload_a)
        self.assertEqual(bundle.read_block(1), payload_b)

    def test_negative_base_offset_fails_closed(self):
        data, _, _ = _build_synthetic_bundle()
        with self.assertRaises(ValueError):
            unitycn.UnityCnBundle.parse(
                data,
                unitycn_key=KEY,
                unitycn_sig=SIG,
                base_off=-1,
            )

    def test_wrong_key_fails_closed(self):
        data, _, _ = _build_synthetic_bundle()
        with self.assertRaises(ValueError):
            unitycn.UnityCnBundle.parse(data, unitycn_key=b"0" * 16, unitycn_sig=SIG)

    def test_wrong_signature_fails_closed(self):
        data, _, _ = _build_synthetic_bundle()
        with self.assertRaises(ValueError):
            unitycn.UnityCnBundle.parse(data, unitycn_key=KEY, unitycn_sig=b"1" * 16)

    def test_truncated_header_fails_closed(self):
        with self.assertRaises(ValueError):
            unitycn.UnityCnBundle.parse(b"too short")


if __name__ == "__main__":
    unittest.main()
