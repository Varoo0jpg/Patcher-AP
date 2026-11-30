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

If the default key hypothesis fails, pass your own candidates once you
have independently and legitimately derived them from your own local
install (this script does not attempt to extract any key itself):

    python scripts/probe_unitycn_bundle.py --file foo.r \\
        --key-hex 6a346c3233626835233335682633323 1 \\
        --sig-hex 23246d616e6a75756e6974792a214  0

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
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from formats import unitycn  # noqa: E402


def _looks_text_like(data: bytes) -> str:
    """Very rough heuristic only, never a reliable content classifier."""
    if not data:
        return "empty"
    printable = sum(1 for b in data if 0x20 <= b < 0x7F or b in (0x09, 0x0A, 0x0D))
    ratio = printable / len(data)
    if ratio > 0.85:
        return "mostly-ascii-printable"
    # crude UTF-16LE heuristic: every other byte is 0x00 for latin ranges
    if len(data) >= 4:
        zero_odd = sum(1 for i in range(1, min(len(data), 200), 2) if data[i] == 0)
        if zero_odd / max(1, min(len(data), 200) // 2) > 0.6:
            return "possibly-utf16le"
    return "binary-or-non-latin-text"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", required=True, help="Path to a single TC bundle (.r) file to probe")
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
        "key_source": "override" if args.key_hex else "jp-reference-hypothesis",
        "sig_source": "override" if args.sig_hex else "jp-reference-hypothesis",
        "parse_succeeded": False,
    }

    data = input_path.read_bytes()

    try:
        bundle = unitycn.UnityCnBundle.parse(data, unitycn_key=key, unitycn_sig=sig)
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
    report["unity_player_version"] = bundle.unity_player_version
    report["unity_engine_version"] = bundle.unity_engine_version
    report["bundle_declared_size"] = bundle.fsize
    report["block_count"] = len(bundle.blocks)
    report["directory_entry_count"] = len(bundle.dirs)
    report["directory_sample"] = [
        {"name": d.name, "size": d.size} for d in bundle.dirs[: args.max_dirs]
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
        "Only header metadata, directory entry names/sizes, and (if enabled) "
        "a short hex preview of one block were read.",
        "No asset content was exported, translated, or modified.",
        "A successful parse confirms this key/signature pair unlocks THIS "
        "file's header; it does not by itself confirm every bundle in the "
        "client uses the same pair, nor that any text found is safe or "
        "legally clear to redistribute.",
    ]

    _write_report(output_path, report)
    print("Parse SUCCEEDED.")
    print(f"Unity player version: {bundle.unity_player_version}")
    print(f"Unity engine version: {bundle.unity_engine_version}")
    print(f"Blocks: {len(bundle.blocks)}  Directory entries: {len(bundle.dirs)}")
    print(f"Report written to: {output_path}")
    return 0


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
