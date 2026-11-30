#!/usr/bin/env python3
"""Read-only feasibility probe for one Azur Promilia TC bundle (`.r`) file.

What this does
--------------
1. Opens exactly ONE bundle file supplied via --file, in read-only mode.
2. Tries to parse it as a UnityFS/UnityCN container using the supplied
   (or default hypothesis) 16-byte key and signature.
3. If parsing succeeds, reports bundle metadata, Unity version strings,
   and the internal directory (asset file names) — nothing more.
4. Optionally decompresses ONE small block (--peek-block, default: the
   first block under --peek-max-bytes) purely to confirm the pipeline
   works end-to-end, and prints a short hex preview plus a heuristic
   text-likeness check. It does NOT dump full asset or text content,
   and it NEVER writes to the input file.

This script uses only the Python standard library.

Usage
-----
    python scripts/probe_unitycn_bundle.py --file "D:\\...\\somefile.r"

The script intentionally has no key-search or brute-force mode.
Do not guess alternative values. The default values are a JP-reference
hypothesis and should remain unconfirmed for TC until a successful
read-only validation is obtained from a real TC bundle.

Safety
------
- Opens the input file read-only; never writes to it.
- The JSON report is written under <project_root>/reports/, never
  inside the folder you pointed --file at.
- A successful parse against a TC file does NOT confirm the same key
  decrypts every bundle, nor that any text inside is reachable or safe
  to modify. Treat this purely as an early feasibility signal.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from formats import unitycn  # noqa: E402


def _looks_text_like(data: bytes) -> str:
    """Conservative heuristic; structured binary must not be mistaken for UTF-16."""
    if not data:
        return "empty"

    sample = data[:2000]
    printable = sum(
        1 for b in sample
        if 0x20 <= b < 0x7F or b in (0x09, 0x0A, 0x0D)
    )
    if printable / len(sample) > 0.85:
        return "mostly-ascii-printable"

    if len(sample) >= 16:
        pairs = len(sample) // 2
        aligned = sample[: pairs * 2]
        even_zero = sum(aligned[i] == 0 for i in range(0, len(aligned), 2))
        odd_zero = sum(aligned[i] == 0 for i in range(1, len(aligned), 2))
        even_zero_ratio = even_zero / max(1, pairs)
        odd_zero_ratio = odd_zero / max(1, pairs)

        decoded_le = aligned.decode("utf-16-le", errors="ignore")
        readable_le = sum(ch.isprintable() or ch.isspace() for ch in decoded_le)
        readable_ratio_le = readable_le / max(1, len(decoded_le))
        replacement_ratio_le = decoded_le.count("\ufffd") / max(1, len(decoded_le))
        if (
            odd_zero_ratio > 0.70
            and even_zero_ratio < 0.20
            and readable_ratio_le > 0.80
            and replacement_ratio_le < 0.05
        ):
            return "possibly-utf16le"

        decoded_be = aligned.decode("utf-16-be", errors="ignore")
        readable_be = sum(ch.isprintable() or ch.isspace() for ch in decoded_be)
        readable_ratio_be = readable_be / max(1, len(decoded_be))
        replacement_ratio_be = decoded_be.count("\ufffd") / max(1, len(decoded_be))
        if (
            even_zero_ratio > 0.70
            and odd_zero_ratio < 0.20
            and readable_ratio_be > 0.80
            and replacement_ratio_be < 0.05
        ):
            return "possibly-utf16be"

    null_ratio = sample.count(0) / len(sample)
    if null_ratio > 0.10:
        return "binary-or-structured-data"
    return "binary-or-non-latin-text"


def _bundle_structure_summary(bundle: unitycn.UnityCnBundle, input_size: int) -> dict:
    """Report block and directory bounds without exporting asset contents."""
    compressed_total = sum(block.c_size for block in bundle.blocks)
    uncompressed_total = sum(block.u_size for block in bundle.blocks)
    block_end = max(
        (block.file_offset + block.c_size for block in bundle.blocks),
        default=bundle.data_start,
    )
    directory_end = max(
        (entry.offset + entry.size for entry in bundle.dirs),
        default=0,
    )
    dir_ranges_valid = all(
        entry.offset >= 0
        and entry.size >= 0
        and entry.offset + entry.size <= uncompressed_total
        for entry in bundle.dirs
    )
    declared_end = bundle.base_off + bundle.fsize
    trailing_start = declared_end
    trailing = bundle.src[trailing_start:] if trailing_start <= len(bundle.src) else b""
    return {
        "input_file_size": input_size,
        "bundle_declared_size": bundle.fsize,
        "declared_size_matches_input": bundle.fsize == input_size - bundle.base_off,
        "declared_vs_input_delta_bytes": (input_size - bundle.base_off) - bundle.fsize,
        "block_data_start_offset": bundle.data_start,
        "blocks_compressed_bytes_total": compressed_total,
        "blocks_decompressed_bytes_total": uncompressed_total,
        "declared_size_minus_block_bytes": bundle.fsize - compressed_total,
        "last_block_end_offset": block_end,
        "block_data_within_input_file": bundle.base_off + block_end <= input_size,
        "block_data_within_declared_size": block_end <= bundle.fsize,
        "directory_max_end_offset": directory_end,
        "directory_ranges_within_decompressed_blocks": dir_ranges_valid,
        "trailing_data": {
            "offset": trailing_start,
            "size_bytes": len(trailing),
            "sha256": hashlib.sha256(trailing).hexdigest() if trailing else None,
            "preview_hex": trailing[:32].hex(),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", required=True, help="Path to a single TC bundle (.r) file to probe")
    parser.add_argument(
        "--base-offset",
        type=lambda value: int(value, 0),
        default=0,
        help="Explicit byte offset where a UnityFS bundle begins (decimal or 0x-prefixed hex; default 0)",
    )
    parser.add_argument("--key-hex", default=None, help="Override UnityCN key as 32 hex chars (16 bytes)")
    parser.add_argument("--sig-hex", default=None, help="Override UnityCN signature as 32 hex chars (16 bytes)")
    parser.add_argument("--max-dirs", type=int, default=50, help="Max directory entries to list (default 50)")
    parser.add_argument("--peek-block", type=int, default=0, help="Block index to decompress for a short preview (default 0)")
    parser.add_argument("--peek-max-bytes", type=int, default=256, help="Max bytes of the peeked block to include (default 256)")
    parser.add_argument("--no-peek", action="store_true", help="Skip decompressing any block; header/directory only")
    parser.add_argument("--output", default=None, help="Report path (default: reports/unitycn-probe-<timestamp>.json next to this repo)")
    args = parser.parse_args()

    key = unitycn.UNITYCN_KEY_HYPOTHESIS
    sig = unitycn.UNITYCN_SIG_HYPOTHESIS
    if args.key_hex:
        key = bytes.fromhex(args.key_hex)
    if args.sig_hex:
        sig = bytes.fromhex(args.sig_hex)

    input_path = Path(args.file).expanduser().resolve(strict=True)
    if not input_path.is_file():
        print(f"ERROR: not a file: {input_path}", file=sys.stderr)
        return 1

    project_root = Path(__file__).resolve().parent.parent
    if args.output:
        output_path = Path(args.output).expanduser().resolve()
    else:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_path = project_root / "reports" / f"unitycn-probe-{stamp}.json"
    if input_path.parent in output_path.parents or output_path == input_path:
        print("ERROR: refusing to write the report inside the probed file's directory.", file=sys.stderr)
        return 1

    report: dict = {
        "title": "UnityFS/UnityCN bundle feasibility probe",
        "mode": "READ-ONLY",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "input_file": str(input_path),
        "input_file_size": input_path.stat().st_size,
        "requested_base_offset": args.base_offset,
        "key_source": "override" if args.key_hex else "jp-reference-hypothesis",
        "sig_source": "override" if args.sig_hex else "jp-reference-hypothesis",
        "parse_succeeded": False,
    }

    data = input_path.read_bytes()
    report["input_sha256"] = hashlib.sha256(data).hexdigest()

    try:
        bundle = unitycn.UnityCnBundle.parse(
            data,
            unitycn_key=key,
            unitycn_sig=sig,
            base_off=args.base_offset,
        )
    except Exception as exc:  # noqa: BLE001 - we want to report any failure reason
        report["parse_succeeded"] = False
        report["error"] = str(exc)
        report["notes"] = [
            "Parsing failed. This does not necessarily mean the file is not a "
            "UnityFS/UnityCN bundle — it may mean this key/signature pair does "
            "not apply to the TC client, or the file is a different format "
            "(e.g. a plain, unencrypted UnityFS bundle).",
            "Do not assume the JP-client key applies to TC without this kind "
            "of positive, local confirmation.",
        ]
        _write_report(output_path, report)
        print(f"Parse FAILED: {exc}")
        print(f"Report written to: {output_path}")
        return 0

    report["parse_succeeded"] = True
    report["bundle_base_offset"] = bundle.base_off
    report["unity_player_version"] = bundle.unity_player_version
    report["unity_engine_version"] = bundle.unity_engine_version
    report["bundle_structure"] = _bundle_structure_summary(bundle, len(data))
    report["block_count"] = len(bundle.blocks)
    report["directory_entry_count"] = len(bundle.dirs)
    report["directory_sample"] = [
        {"name": d.name, "offset": d.offset, "size": d.size, "flags": d.flags}
        for d in bundle.dirs[: args.max_dirs]
    ]
    report["directory_truncated"] = len(bundle.dirs) > args.max_dirs

    if not args.no_peek and bundle.blocks:
        idx = max(0, min(args.peek_block, len(bundle.blocks) - 1))
        try:
            decoded = bundle.read_block(idx)
            preview = decoded[: args.peek_max_bytes]
            report["peek"] = {
                "block_index": idx,
                "decompressed_size": len(decoded),
                "preview_byte_count": len(preview),
                "preview_hex": preview.hex(),
                "heuristic_content_guess": _looks_text_like(decoded[:2000]),
            }
        except Exception as exc:  # noqa: BLE001
            report["peek_error"] = str(exc)

    report["notes"] = [
        "Only header metadata, directory entry names/sizes, block-size totals, "
        "and (if enabled) a short hex preview of one block were read.",
        "The text-likeness label is a conservative heuristic, not proof that a "
        "block contains a translation table.",
        "No asset content was exported, translated, or modified.",
        "A successful parse confirms this key/signature pair unlocks THIS "
        "file's header; it does not by itself confirm every bundle in the "
        "client uses the same pair, nor that any text found is safe or "
        "legally clear to redistribute.",
    ]

    _write_report(output_path, report)
    print("Parse SUCCEEDED.")
    print(f"Bundle base offset: {bundle.base_off}")
    print(f"Unity player version: {bundle.unity_player_version}")
    print(f"Unity engine version: {bundle.unity_engine_version}")
    metrics = report["bundle_structure"]
    print(f"Blocks: {len(bundle.blocks)}  Directory entries: {len(bundle.dirs)}")
    print(
        "Block data: "
        f"{metrics['blocks_compressed_bytes_total']} compressed bytes -> "
        f"{metrics['blocks_decompressed_bytes_total']} decompressed bytes"
    )
    print(
        "Bundle size: "
        f"declared={metrics['bundle_declared_size']} "
        f"input={metrics['input_file_size']} "
        f"delta={metrics['declared_vs_input_delta_bytes']}"
    )
    trailing = metrics["trailing_data"]
    print(
        "Trailing data: "
        f"offset={trailing['offset']} size={trailing['size_bytes']} "
        f"sha256={trailing['sha256'] or 'none'} "
        f"preview={trailing['preview_hex'] or 'empty'}"
    )
    print(
        "Declared size minus compressed blocks: "
        f"{metrics['declared_size_minus_block_bytes']} bytes"
    )
    print(f"Report written to: {output_path}")
    return 0


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
