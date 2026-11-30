#!/usr/bin/env python3
"""Read-only scanner for sequential UnityFS/UnityCN bundles in one .r file.

Starting at byte 0, this scanner parses a bundle, advances by that bundle's
declared size, and repeats only when the next exact boundary starts with
b"UnityFS\\0". It never scans arbitrary offsets and never writes to the input.

Run:
    python scripts/scan_unityfs_chain.py --file "D:\\...\\bundle.r"
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from formats import unitycn  # noqa: E402

MAGIC = b"UnityFS\x00"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def scan_chain(
    data: bytes,
    *,
    max_bundles: int = 64,
    unitycn_key: bytes = unitycn.UNITYCN_KEY_HYPOTHESIS,
    unitycn_sig: bytes = unitycn.UNITYCN_SIG_HYPOTHESIS,
) -> dict[str, Any]:
    """Parse a chain using only exact declared bundle boundaries."""
    if max_bundles < 1:
        raise ValueError("max_bundles must be at least 1")

    result: dict[str, Any] = {
        "status": "SCANNING",
        "file_size": len(data),
        "file_sha256": _sha256(data),
        "bundle_count": 0,
        "bundles": [],
        "next_offset": 0,
        "stop_reason": None,
        "trailing_region": None,
        "error": None,
    }

    offset = 0
    while offset < len(data):
        if len(result["bundles"]) >= max_bundles:
            result["status"] = "LIMIT_REACHED"
            result["next_offset"] = offset
            result["stop_reason"] = "max_bundles_limit"
            break

        if data[offset : offset + len(MAGIC)] != MAGIC:
            tail = data[offset:]
            result["status"] = "COMPLETE_WITH_TRAILING_DATA"
            result["next_offset"] = offset
            result["stop_reason"] = "next_boundary_is_not_unityfs"
            result["trailing_region"] = {
                "offset": offset,
                "size_bytes": len(tail),
                "sha256": _sha256(tail) if tail else None,
                "preview_hex": tail[:32].hex(),
            }
            break

        try:
            bundle = unitycn.UnityCnBundle.parse(
                data,
                unitycn_key=unitycn_key,
                unitycn_sig=unitycn_sig,
                base_off=offset,
            )
        except Exception as exc:  # report the exact boundary failure
            result["status"] = "CHAIN_PARSE_ERROR"
            result["next_offset"] = offset
            result["stop_reason"] = "unityfs_signature_found_but_bundle_parse_failed"
            result["error"] = f"offset {offset}: {type(exc).__name__}: {exc}"
            break

        end = offset + bundle.fsize
        if bundle.fsize <= 0 or end <= offset or end > len(data):
            result["status"] = "CHAIN_PARSE_ERROR"
            result["next_offset"] = offset
            result["stop_reason"] = "invalid_declared_bundle_end"
            result["error"] = (
                f"offset {offset}: declared size {bundle.fsize} "
                f"ends at {end}, file size is {len(data)}"
            )
            break

        compressed_total = sum(block.c_size for block in bundle.blocks)
        decompressed_total = sum(block.u_size for block in bundle.blocks)
        block_end_relative = max(
            (block.file_offset + block.c_size for block in bundle.blocks),
            default=bundle.data_start,
        )
        directory_ranges_valid = all(
            entry.offset >= 0
            and entry.size >= 0
            and entry.offset + entry.size <= decompressed_total
            for entry in bundle.dirs
        )
        block_bounds_valid = (
            bundle.data_start <= block_end_relative <= bundle.fsize
            and offset + block_end_relative <= end
        )

        item = {
            "index": len(result["bundles"]),
            "base_offset": offset,
            "declared_size": bundle.fsize,
            "end_offset": end,
            "unity_player_version": bundle.unity_player_version,
            "unity_engine_version": bundle.unity_engine_version,
            "block_count": len(bundle.blocks),
            "directory_entry_count": len(bundle.dirs),
            "compressed_block_bytes": compressed_total,
            "decompressed_block_bytes": decompressed_total,
            "declared_size_minus_compressed_blocks": bundle.fsize - compressed_total,
            "block_data_bounds_valid": block_bounds_valid,
            "directory_ranges_valid": directory_ranges_valid,
            "directory": [
                {
                    "name": entry.name,
                    "offset": entry.offset,
                    "size": entry.size,
                    "flags": entry.flags,
                }
                for entry in bundle.dirs
            ],
        }
        result["bundles"].append(item)
        offset = end
        result["next_offset"] = offset

    else:
        result["status"] = "COMPLETE"
        result["stop_reason"] = "end_of_file"

    result["bundle_count"] = len(result["bundles"])
    if result["status"] == "SCANNING":
        result["status"] = "COMPLETE"
        result["stop_reason"] = "end_of_file"

    if result["status"] in ("COMPLETE", "COMPLETE_WITH_TRAILING_DATA"):
        invalid = [
            item["index"]
            for item in result["bundles"]
            if not item["block_data_bounds_valid"] or not item["directory_ranges_valid"]
        ]
        result["bundles_with_invalid_ranges"] = invalid
        if invalid:
            result["status"] = "COMPLETE_WITH_RANGE_WARNINGS"

    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, help="One local .r file to scan read-only")
    parser.add_argument("--max-bundles", type=int, default=64, help="Safety cap (default 64)")
    parser.add_argument("--output", help="Optional report path; default is reports/unityfs-chain-<UTC>.json")
    args = parser.parse_args()

    path = Path(args.file).expanduser().resolve(strict=True)
    if not path.is_file():
        print(f"ERROR: not a file: {path}", file=sys.stderr)
        return 2

    data = path.read_bytes()
    report = {
        "title": "Sequential UnityFS/UnityCN chain scan",
        "mode": "READ-ONLY",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "input_file": str(path),
        "chain": scan_chain(data, max_bundles=args.max_bundles),
    }

    project_root = Path(__file__).resolve().parent.parent
    if args.output:
        output_path = Path(args.output).expanduser().resolve()
    else:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_path = project_root / "reports" / f"unityfs-chain-{stamp}.json"

    if output_path == path or path.parent in output_path.parents:
        print("ERROR: refusing to write report inside the input file's directory.", file=sys.stderr)
        return 2

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"ERROR: cannot write report: {exc}", file=sys.stderr)
        return 2

    chain = report["chain"]
    print(f"Status: {chain['status']}")
    print(f"Bundles parsed: {chain['bundle_count']}")
    for item in chain["bundles"]:
        print(
            f"[{item['index']}] offset={item['base_offset']} "
            f"size={item['declared_size']} end={item['end_offset']} "
            f"blocks={item['block_count']} dirs={item['directory_entry_count']} "
            f"compressed={item['compressed_block_bytes']} "
            f"decompressed={item['decompressed_block_bytes']}"
        )
        print(
            f"    ranges: block={'OK' if item['block_data_bounds_valid'] else 'INVALID'}, "
            f"directory={'OK' if item['directory_ranges_valid'] else 'INVALID'}"
        )
        for entry in item["directory"]:
            print(
                f"    {entry['name']} | offset={entry['offset']} "
                f"size={entry['size']} flags=0x{entry['flags']:08x}"
            )
    if chain["trailing_region"]:
        tail = chain["trailing_region"]
        print(
            f"Trailing region: offset={tail['offset']} size={tail['size_bytes']} "
            f"sha256={tail['sha256']} preview={tail['preview_hex']}"
        )
    if chain["error"]:
        print(f"ERROR: {chain['error']}", file=sys.stderr)
    print(f"Report: {output_path}")
    return 1 if chain["status"] in ("CHAIN_PARSE_ERROR", "LIMIT_REACHED") else 0


if __name__ == "__main__":
    raise SystemExit(main())
