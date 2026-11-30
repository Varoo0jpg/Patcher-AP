#!/usr/bin/env python3
"""Read-only probe for Ruza-layout VStringPool candidates in a TC raw package.

The mmap key is read from an existing Ruza-Lang checkout. No key, resource
payload, or game file is copied or modified by this diagnostic.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any, BinaryIO

HEADER_OFFSET = 4120
HEADER_SIZE = 24
SECTION_HEADER_SIZE = 20
REFERENCE_MIN_COUNT = 500_000


def xor_mmap(data: bytes, file_start_offset: int, key4096: bytes) -> bytes:
    if len(key4096) != 4096:
        raise ValueError("mmap key must be exactly 4096 bytes")
    out = bytearray(data)
    for i in range(len(out)):
        pos = file_start_offset + i
        shift = key4096[(pos >> 12) & 0xFF]
        out[i] ^= key4096[((pos & 0xFFF) + shift) & 0xFFF]
    return bytes(out)


def read_exact_at(stream: BinaryIO, offset: int, length: int) -> bytes:
    stream.seek(offset)
    data = stream.read(length)
    if len(data) != length:
        raise ValueError(f"short read at offset {offset}: {len(data)} of {length} bytes")
    return data


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _no_match(reason: str, **details: Any) -> dict[str, Any]:
    return {"classification": "NO_MATCH", "reason": reason, **details}


def probe_file(path: Path, key4096: bytes, *, sample_limit: int = 16) -> dict[str, Any]:
    """Check a candidate using the reference header layout plus sampled offsets."""
    file_size = path.stat().st_size
    result: dict[str, Any] = {
        "name": path.name,
        "size_bytes": file_size,
        "prefix_hex": b"",
        "classification": "NO_MATCH",
    }
    if file_size < HEADER_OFFSET + HEADER_SIZE:
        result.update(_no_match("file_too_small_for_reference_header"))
        return result

    with path.open("rb") as stream:
        result["prefix_hex"] = read_exact_at(stream, 0, min(16, file_size)).hex()
        encrypted_header = read_exact_at(stream, HEADER_OFFSET, HEADER_SIZE)
        header = xor_mmap(encrypted_header, HEADER_OFFSET, key4096)
        hash_bytes, hash_start = struct.unpack_from("<II", header, 0)
        result["reference_header"] = {
            "hash_bytes": hash_bytes,
            "hash_start": hash_start,
        }
        if hash_start != HEADER_OFFSET:
            result.update(_no_match("hash_start_does_not_match_reference", **result.get("reference_header", {})))
            return result

        section_offset = HEADER_OFFSET + hash_bytes
        if section_offset < HEADER_OFFSET or section_offset + SECTION_HEADER_SIZE > file_size:
            result.update(_no_match("string_section_header_out_of_bounds", string_section_offset=section_offset))
            return result

        encrypted_section_header = read_exact_at(stream, section_offset, SECTION_HEADER_SIZE)
        section_header = xor_mmap(encrypted_section_header, section_offset, key4096)
        total_bytes, section_start, offset_table_start, data_start, count = struct.unpack("<IIIII", section_header)
        result["string_section"] = {
            "offset": section_offset,
            "total_bytes": total_bytes,
            "section_start": section_start,
            "offset_table_start": offset_table_start,
            "data_start": data_start,
            "entry_count": count,
        }

        checks = {
            "total_bytes_matches_file_tail": total_bytes == file_size - section_offset,
            "section_start_matches_file_offset": section_start == section_offset,
            "offset_table_follows_header": offset_table_start == section_offset + SECTION_HEADER_SIZE,
            "entry_count_nonzero": count > 0,
        }
        table_end = offset_table_start + count * 4
        checks["offset_table_within_file"] = (
            offset_table_start >= section_offset + SECTION_HEADER_SIZE
            and table_end <= file_size
        )
        checks["data_follows_offset_table"] = data_start >= table_end and data_start <= file_size
        result["header_checks"] = checks
        failed = [name for name, passed in checks.items() if not passed]
        if failed:
            result.update(_no_match("reference_section_header_validation_failed", failed_checks=failed))
            return result

        # Sample deterministic positions across the offset table without loading it all.
        points = {0, count - 1}
        for n in range(1, sample_limit - 1):
            points.add((n * (count - 1)) // (sample_limit - 1))
        sample_indices = sorted(points)[:sample_limit]
        samples: list[dict[str, int]] = []
        invalid_samples: list[dict[str, int | str]] = []
        for index in sample_indices:
            entry_pos = offset_table_start + index * 4
            encrypted_offset = read_exact_at(stream, entry_pos, 4)
            decoded_offset = xor_mmap(encrypted_offset, entry_pos, key4096)
            (absolute_string_offset,) = struct.unpack("<I", decoded_offset)
            if absolute_string_offset < data_start or absolute_string_offset + 4 > file_size:
                invalid_samples.append({"index": index, "offset": absolute_string_offset, "reason": "string_offset_out_of_bounds"})
                continue
            encrypted_length = read_exact_at(stream, absolute_string_offset, 4)
            decoded_length = xor_mmap(encrypted_length, absolute_string_offset, key4096)
            (string_length,) = struct.unpack("<i", decoded_length)
            if string_length >= 0 and absolute_string_offset + 4 + string_length > file_size:
                invalid_samples.append({"index": index, "offset": absolute_string_offset, "length": string_length, "reason": "string_payload_out_of_bounds"})
                continue
            samples.append({"index": index, "offset": absolute_string_offset, "length": string_length})

        result["sampled_entries"] = samples
        result["invalid_samples"] = invalid_samples
        if invalid_samples or not samples:
            result.update(_no_match("sampled_string_offsets_failed_validation"))
            return result

        result["classification"] = "RUZA_LAYOUT_CANDIDATE"
        result["meets_reference_count_threshold"] = count >= REFERENCE_MIN_COUNT
        result["note"] = (
            "Header and sampled offset records match the Ruza reference layout. "
            "This is a candidate only; TC semantic identity and full-table validity are not proven."
        )
        return result


def scan_directory(raw_dir: Path, key4096: bytes) -> dict[str, Any]:
    paths = sorted(p for p in raw_dir.glob("*.r") if p.is_file())
    files: list[dict[str, Any]] = []
    for path in paths:
        try:
            item = probe_file(path, key4096)
            item["sha256"] = sha256_file(path)
        except Exception as exc:
            item = {
                "name": path.name,
                "size_bytes": path.stat().st_size if path.exists() else None,
                "classification": "PROBE_ERROR",
                "error": f"{type(exc).__name__}: {exc}",
            }
        files.append(item)

    candidates = [item["name"] for item in files if item["classification"] == "RUZA_LAYOUT_CANDIDATE"]
    return {
        "status": "COMPLETE",
        "mode": "READ-ONLY",
        "directory": str(raw_dir),
        "file_count": len(files),
        "candidate_count": len(candidates),
        "candidate_files": candidates,
        "reference_count_threshold": REFERENCE_MIN_COUNT,
        "files": files,
        "limitations": [
            "The 500,000-entry threshold is recorded as a Ruza reference heuristic, not used to reject TC candidates.",
            "A layout candidate is not proof that the file is the active TC VStringPool.",
            "Only deterministic samples of the offset table are checked; no game file is modified.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", required=True, help="TC .res/raw_base_package/BundleFiles directory")
    parser.add_argument("--reference-root", required=True, help="Local Ruza-Lang checkout root")
    parser.add_argument("--output", help="Optional JSON report path")
    args = parser.parse_args()

    try:
        raw_dir = Path(args.raw_dir).expanduser().resolve(strict=True)
        if not raw_dir.is_dir():
            raise ValueError(f"raw-dir is not a directory: {raw_dir}")
        reference_root = Path(args.reference_root).expanduser().resolve(strict=True)
        key_path = reference_root / "resources" / "mmap_key_4096.bin"
        key4096 = key_path.read_bytes()
        if len(key4096) != 4096:
            raise ValueError(f"Expected a 4096-byte reference mmap key at {key_path}; got {len(key4096)}")

        report = {
            "title": "TC raw_base_package VStringPool candidate probe",
            "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "reference": "notnedar/ruza-lang local checkout; read-only mmap key and structural reference",
            "mmap_key_path": str(key_path),
            "mmap_key_sha256": hashlib.sha256(key4096).hexdigest(),
            "scan": scan_directory(raw_dir, key4096),
        }
        if args.output:
            output = Path(args.output).expanduser().resolve()
        else:
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            output = Path(__file__).resolve().parent.parent / "reports" / f"vstring-candidates-{stamp}.json"
        if output == raw_dir or raw_dir in output.parents:
            raise ValueError("Refusing to write the report inside the game resource directory")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        scan = report["scan"]
        print(f"Status: {scan['status']}")
        print(f"Files scanned: {scan['file_count']}")
        print(f"Ruza-layout candidates: {scan['candidate_count']}")
        for item in scan["files"]:
            extra = ""
            if item.get("string_section"):
                extra = f" count={item['string_section']['entry_count']} section={item['string_section']['offset']}"
            if item.get("classification") == "PROBE_ERROR":
                extra = f" error={item.get('error')}"
            print(f"[{item['classification']}] {item['name']} size={item['size_bytes']}{extra}")
        print(f"Report: {output}")
        return 0 if scan["file_count"] > 0 else 1
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
