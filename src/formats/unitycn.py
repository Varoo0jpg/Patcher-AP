"""Read-only UnityFS / UnityCN asset-bundle parser.

Scope and intent
-----------------
This module *reads* Unity ``UnityFS`` asset bundles that use the
"UnityCN" block-encryption scheme (a nibble-substitution cipher layered
on top of the LZ4-compressed block stream, as used by several Unity
games that ship an encrypted-bundle plugin). It is used by this project
purely for **localization feasibility research**: confirming whether a
given 16-byte key/signature pair unlocks the bundle headers of an
*already-owned, already-installed* game client, and — once unlocked —
listing the bundle's internal directory (file names only) so we can
judge whether text resources are reachable through a documented,
non-destructive pipeline.

This module intentionally does **not**:

- write, patch, re-encrypt, or re-compress any bundle;
- defeat an anti-cheat, DRM, or authentication control (UnityCN here is
  an asset-container encoding, not a security/integrity control on the
  running game process);
- bundle or hardcode a secret that is not already public domain
  knowledge about the open "UnityCN" bundle format. The default
  constants below are a *hypothesis* carried over from a JP-client
  reference implementation; this module requires the caller to confirm
  — via :func:`UnityCnBundle.parse` returning successfully against a
  real TC file — that the same constants apply to the TC client before
  anyone treats them as verified for TC.

Provenance / attribution
-------------------------
The parsing algorithm (header layout, nibble-substitution cipher
construction, and LZ4 block framing) is ported and translated from the
Rust implementation in ``notnedar/ruza-lang`` (MIT License,
Copyright (c) 2026 Ruza-Lang Contributors). See
``src/formats/THIRD_PARTY_NOTICES.md`` for the full notice. The
underlying "UnityCN" bundle-encryption scheme itself is a publicly
documented, widely re-implemented Unity asset-bundle format (also
covered by independent open-source tools such as AssetStudio's
UnityCN plugin); no proprietary material from the game itself is
embedded in this file.

Everything here is pure Python standard library — no third-party
packages are required to run it.
"""
from __future__ import annotations

import dataclasses
import struct
from typing import List, Optional


# ---------------------------------------------------------------------------
# Known public "UnityCN" constants (see provenance note above).
#
# IMPORTANT: this is a *hypothesis* for the TC client, carried over from a
# JP-client reference. Do not treat a successful parse against TC data as
# proof of anything beyond "this constant pair unlocks this specific file".
# ---------------------------------------------------------------------------
UNITYCN_KEY_HYPOTHESIS = b"z4l23bh5#35h&321"
UNITYCN_SIG_HYPOTHESIS = b"#$manjuuunity*!@"

assert len(UNITYCN_KEY_HYPOTHESIS) == 16
assert len(UNITYCN_SIG_HYPOTHESIS) == 16


# ---------------------------------------------------------------------------
# Minimal, self-contained AES-128 single-block ECB *encryption* primitive.
#
# Only single-block encryption is needed (the cipher below uses AES as a
# keyed pseudo-random function over fixed 16-byte values, never over the
# bulk asset payload). A full AES implementation would be overkill and
# would pull in a dependency most users will not already have installed.
# Correctness is checked by `self_test()` against the FIPS-197 vector.
# ---------------------------------------------------------------------------

# The AES S-box is error-prone to hand-transcribe, so it is built
# programmatically here (standard multiplicative-inverse + affine
# transform over GF(2^8)) and verified against the FIPS-197 test vector
# in self_test() below.
def _build_sbox() -> bytes:
    p = q = 1
    sbox = [0] * 256
    sbox[0] = 0x63
    for _ in range(255):
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        p &= 0xFF
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        if q & 0x80:
            q ^= 0x09
        q &= 0xFF
        xformed = (
            q
            ^ ((q << 1 | q >> 7) & 0xFF)
            ^ ((q << 2 | q >> 6) & 0xFF)
            ^ ((q << 3 | q >> 5) & 0xFF)
            ^ ((q << 4 | q >> 4) & 0xFF)
        ) & 0xFF
        sbox[p] = xformed ^ 0x63
    return bytes(sbox)


_SBOX = _build_sbox()
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _key_expansion_128(key: bytes) -> List[List[int]]:
    """Expand a 16-byte AES-128 key into 11 round keys (each 4 words)."""
    assert len(key) == 16
    words = [list(key[4 * i : 4 * i + 4]) for i in range(4)]
    for i in range(4, 44):
        temp = list(words[i - 1])
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_SBOX[b] for b in temp]
            temp[0] ^= _RCON[i // 4 - 1]
        words.append([words[i - 4][j] ^ temp[j] for j in range(4)])
    return [words[4 * r : 4 * r + 4] for r in range(11)]


def _add_round_key(state: List[List[int]], round_key: List[List[int]]) -> None:
    for c in range(4):
        for r in range(4):
            state[r][c] ^= round_key[c][r]


def _sub_bytes(state: List[List[int]]) -> None:
    for r in range(4):
        for c in range(4):
            state[r][c] = _SBOX[state[r][c]]


def _shift_rows(state: List[List[int]]) -> None:
    for r in range(1, 4):
        state[r] = state[r][r:] + state[r][:r]


def _xtime(a: int) -> int:
    a <<= 1
    if a & 0x100:
        a ^= 0x11B
    return a & 0xFF


def _mix_single_column(col: List[int]) -> List[int]:
    t = col[0] ^ col[1] ^ col[2] ^ col[3]
    u = col[0]
    col = col[:]
    col[0] ^= t ^ _xtime(col[0] ^ col[1])
    col[1] ^= t ^ _xtime(col[1] ^ col[2])
    col[2] ^= t ^ _xtime(col[2] ^ col[3])
    col[3] ^= t ^ _xtime(col[3] ^ u)
    return col


def _mix_columns(state: List[List[int]]) -> None:
    for c in range(4):
        col = [state[r][c] for r in range(4)]
        col = _mix_single_column(col)
        for r in range(4):
            state[r][c] = col[r]


def aes128_encrypt_block(key: bytes, block: bytes) -> bytes:
    """Encrypt exactly one 16-byte block with AES-128 (no padding, no mode)."""
    if len(key) != 16:
        raise ValueError("AES-128 key must be exactly 16 bytes")
    if len(block) != 16:
        raise ValueError("AES block must be exactly 16 bytes")
    round_keys = _key_expansion_128(key)
    # State is column-major: state[row][col] = block[col*4 + row]
    state = [[block[c * 4 + r] for c in range(4)] for r in range(4)]
    _add_round_key(state, round_keys[0])
    for rnd in range(1, 10):
        _sub_bytes(state)
        _shift_rows(state)
        _mix_columns(state)
        _add_round_key(state, round_keys[rnd])
    _sub_bytes(state)
    _shift_rows(state)
    _add_round_key(state, round_keys[10])
    out = bytearray(16)
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = state[r][c]
    return bytes(out)


def self_test() -> None:
    """Verify the AES-128 port against the standard FIPS-197 test vector."""
    key = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
    plaintext = bytes.fromhex("00112233445566778899aabbccddeeff")
    expected = bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a")
    actual = aes128_encrypt_block(key, plaintext)
    if actual != expected:
        raise AssertionError(
            f"AES-128 self-test FAILED: got {actual.hex()}, expected {expected.hex()}"
        )


def xor16(a: bytes, b: bytes) -> bytes:
    if len(a) != 16 or len(b) != 16:
        raise ValueError("xor16 requires two 16-byte inputs")
    return bytes(x ^ y for x, y in zip(a, b))


# ---------------------------------------------------------------------------
# LZ4 block decompression (the variant Unity uses for bundle blocks).
# ---------------------------------------------------------------------------

def lz4_decompress(src: bytes, dst_len: int) -> bytes:
    dst = bytearray(dst_len)
    sp = 0
    dp = 0
    n = len(src)
    while sp < n:
        token = src[sp]
        sp += 1
        lit_len = token >> 4
        if lit_len == 15:
            while True:
                b = src[sp]
                sp += 1
                lit_len += b
                if b != 255:
                    break
        dst[dp : dp + lit_len] = src[sp : sp + lit_len]
        sp += lit_len
        dp += lit_len
        if sp >= n:
            break
        offset = src[sp] | (src[sp + 1] << 8)
        sp += 2
        match_len = (token & 0x0F) + 4
        if (token & 0x0F) == 15:
            while True:
                b = src[sp]
                sp += 1
                match_len += b
                if b != 255:
                    break
        match_start = dp - offset
        for i in range(match_len):
            dst[dp + i] = dst[match_start + i]
        dp += match_len
    if dp != dst_len:
        raise ValueError(f"LZ4 decompress length mismatch: got {dp}, expected {dst_len}")
    return bytes(dst)


# ---------------------------------------------------------------------------
# UnityCN nibble-substitution block cipher.
# ---------------------------------------------------------------------------

class UnityCnCipher:
    """Derives a per-bundle nibble-substitution table and decrypts blocks.

    This only ever touches the *structural* bytes of each LZ4 block
    (the token byte, length-extension bytes, and match-offset bytes) —
    literal payload bytes are copied through untouched by design of the
    upstream format. See `decrypt_block_in_place`.
    """

    def __init__(self, info_bytes: bytes, info_key: bytes, unitycn_key: bytes):
        dec16 = xor16(aes128_encrypt_block(unitycn_key, info_key), info_bytes)
        index = [0] * 16
        for i in range(8):
            index[2 * i] = dec16[i] >> 4
            index[2 * i + 1] = dec16[i] & 0xF
        inv_index = [0] * 16
        for i in range(16):
            inv_index[index[i]] = i
        s = [0] * 16
        for i in range(4):
            b0 = dec16[8 + 2 * i]
            b1 = dec16[8 + 2 * i + 1]
            s[i] = b0 >> 4
            s[4 + i] = b0 & 0xF
            s[8 + i] = b1 >> 4
            s[12 + i] = b1 & 0xF
        self._index = index
        self._inv_index = inv_index
        self._s = s

    def _r9_at(self, idx: int) -> int:
        s = self._s
        return (
            s[12 + ((idx >> 6) & 3)]
            + s[8 + ((idx >> 4) & 3)]
            + s[4 + ((idx >> 2) & 3)]
            + s[idx & 3]
        ) & 0xFF

    def _decrypt_byte(self, buf: bytearray, off: int, idx: int) -> int:
        b = buf[off]
        r9 = self._r9_at(idx)
        hi = (self._index[b >> 4] - r9) % 16
        lo = (self._index[b & 0xF] - r9) % 16
        res = (hi << 4) | lo
        buf[off] = res
        return res

    def decrypt_block_in_place(self, buf: bytearray, block_index: int) -> None:
        p = 0
        seq_idx = block_index
        n = len(buf)
        while p < n:
            b_idx = seq_idx
            seq_idx += 1
            tok = self._decrypt_byte(buf, p, b_idx)
            p += 1
            b_idx += 1
            lit_len = tok >> 4
            if lit_len == 15:
                while True:
                    e = self._decrypt_byte(buf, p, b_idx)
                    p += 1
                    b_idx += 1
                    lit_len += e
                    if e != 255:
                        break
            p += lit_len  # literal payload bytes are NOT decrypted
            if p >= n:
                break
            self._decrypt_byte(buf, p, b_idx)
            p += 1
            b_idx += 1
            self._decrypt_byte(buf, p, b_idx)
            p += 1
            b_idx += 1
            if (tok & 0xF) == 15:
                while True:
                    e = self._decrypt_byte(buf, p, b_idx)
                    p += 1
                    b_idx += 1
                    if e != 255:
                        break


# ---------------------------------------------------------------------------
# UnityFS container structures.
# ---------------------------------------------------------------------------

@dataclasses.dataclass
class UnityCnBlock:
    u_size: int
    c_size: int
    flags: int
    file_offset: int


@dataclasses.dataclass
class UnityCnDir:
    offset: int
    size: int
    flags: int
    name: str


def _read_cstr(src: bytes, o: int, max_len: int = 128) -> (str, int):
    end_search = src[o : o + max_len]
    idx = end_search.find(b"\x00")
    if idx < 0:
        raise ValueError("Missing null terminator while reading UnityFS header string")
    s = src[o : o + idx].decode("utf-8", errors="replace")
    return s, o + idx + 1


def _align16(value: int) -> int:
    return (value + 15) & ~15


class UnityCnBundle:
    """Parsed (but not fully decoded) view of one UnityFS/UnityCN bundle.

    Construct with :meth:`parse`. Nothing is written back to the source
    file; this class only reads.
    """

    def __init__(
        self,
        *,
        src: bytes,
        base_off: int,
        fsize: int,
        unity_player_version: str,
        unity_engine_version: str,
        data_start: int,
        data_hash: bytes,
        blocks: List[UnityCnBlock],
        dirs: List[UnityCnDir],
        cipher: UnityCnCipher,
    ) -> None:
        self.src = src
        self.base_off = base_off
        self.fsize = fsize
        self.unity_player_version = unity_player_version
        self.unity_engine_version = unity_engine_version
        self.data_start = data_start
        self.data_hash = data_hash
        self.blocks = blocks
        self.dirs = dirs
        self.cipher = cipher

    @classmethod
    def parse(
        cls,
        src: bytes,
        *,
        unitycn_key: bytes = UNITYCN_KEY_HYPOTHESIS,
        unitycn_sig: bytes = UNITYCN_SIG_HYPOTHESIS,
        base_off: int = 0,
    ) -> "UnityCnBundle":
        if base_off < 0:
            raise ValueError("UnityFS base offset cannot be negative")
        if base_off + 64 > len(src):
            raise ValueError("UnityFS header truncated at the requested base offset")
        o = base_off
        sig, o = _read_cstr(src, o)
        if sig != "UnityFS":
            raise ValueError(f"Expected UnityFS signature, got {sig!r}")
        if o + 4 > len(src):
            raise ValueError("UnityFS version field truncated")
        (ver,) = struct.unpack_from(">I", src, o)
        o += 4
        _player_ver, o = _read_cstr(src, o)
        _engine_ver, o = _read_cstr(src, o)
        if o + 20 > len(src):
            raise ValueError("UnityFS size/info header truncated")
        (fsize,) = struct.unpack_from(">q", src, o)
        if fsize <= 0 or fsize > len(src) - base_off:
            raise ValueError(f"UnityFS fsize out of range: {fsize}")
        o += 8
        (c_info,) = struct.unpack_from(">I", src, o)
        o += 4
        (u_info,) = struct.unpack_from(">I", src, o)
        o += 4
        o += 4  # flags (not needed for read-only feasibility parsing)
        if ver >= 7:
            o = base_off + _align16(o - base_off)
        if o + 65 > len(src):
            raise ValueError("UnityCN key block truncated")

        info_bytes = src[o : o + 16]
        info_key = src[o + 16 : o + 32]
        sig_bytes = src[o + 33 : o + 49]
        sig_key = src[o + 49 : o + 65]
        sig_check = xor16(aes128_encrypt_block(unitycn_key, sig_key), sig_bytes)
        if sig_check != unitycn_sig:
            raise ValueError(
                "UnityCN signature check failed: the supplied key/signature pair "
                "does not unlock this bundle. Do not assume the JP-client key "
                "applies to this TC file."
            )

        cipher = UnityCnCipher(info_bytes, info_key, unitycn_key)
        blocks_info_off = _align16((o - base_off) + 65)
        if base_off + blocks_info_off + c_info > len(src):
            raise ValueError("UnityFS blocksInfo out of bounds")
        if u_info > 8 * 1024 * 1024:
            raise ValueError("UnityFS blocksInfo implausibly large; refusing to parse")

        compressed_blocks_info = src[
            base_off + blocks_info_off : base_off + blocks_info_off + c_info
        ]
        blocks_info = lz4_decompress(compressed_blocks_info, u_info)
        data_start = _align16(blocks_info_off + c_info)

        if len(blocks_info) < 24:
            raise ValueError("UnityFS blocksInfo too small")

        data_hash = blocks_info[:16]
        bp = 16
        (b_count,) = struct.unpack_from(">I", blocks_info, bp)
        bp += 4
        if bp + b_count * 10 + 4 > len(blocks_info):
            raise ValueError("UnityFS block table truncated")

        blocks: List[UnityCnBlock] = []
        cur_off = data_start
        for _ in range(b_count):
            u_size, c_size, flags = struct.unpack_from(">IIH", blocks_info, bp)
            blocks.append(UnityCnBlock(u_size=u_size, c_size=c_size, flags=flags, file_offset=cur_off))
            cur_off += c_size
            bp += 10

        (d_count,) = struct.unpack_from(">I", blocks_info, bp)
        bp += 4
        dirs: List[UnityCnDir] = []
        for _ in range(d_count):
            if bp + 20 > len(blocks_info):
                raise ValueError("UnityFS dir table truncated")
            offset, size = struct.unpack_from(">qq", blocks_info, bp)
            bp += 16
            (flags,) = struct.unpack_from(">I", blocks_info, bp)
            bp += 4
            end = blocks_info[bp:].find(b"\x00")
            if end < 0:
                end = 0
            name = blocks_info[bp : bp + end].decode("utf-8", errors="replace")
            bp += end + 1
            dirs.append(UnityCnDir(offset=offset, size=size, flags=flags, name=name))

        return cls(
            src=src,
            base_off=base_off,
            fsize=fsize,
            unity_player_version=_player_ver,
            unity_engine_version=_engine_ver,
            data_start=data_start,
            data_hash=data_hash,
            blocks=blocks,
            dirs=dirs,
            cipher=cipher,
        )

    def read_block(self, idx: int) -> bytes:
        blk = self.blocks[idx]
        cbuf = bytearray(
            self.src[self.base_off + blk.file_offset : self.base_off + blk.file_offset + blk.c_size]
        )
        if blk.flags & 0x100:
            self.cipher.decrypt_block_in_place(cbuf, idx)
        compression_type = blk.flags & 0x3F
        if compression_type == 0:
            return bytes(cbuf)
        return lz4_decompress(bytes(cbuf), blk.u_size)

    def read_all(self) -> bytes:
        return b"".join(self.read_block(i) for i in range(len(self.blocks)))


self_test()  # run the AES-128 correctness check at import time
