"""Read-only audit for the EN/ID dictionary files in a Ruza-Lang checkout.

This tool does not modify the source repository or any game files. It reports
file hashes, dictionary sizes, key coverage, duplicate JSON keys, and basic
placeholder/tag consistency between the English and Indonesian dictionaries.

Run from the Patcher-AP repository root:
    python scripts/audit_translation_source.py --source-root "..\ruza-lang-reference"
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

EXPECTED_FILES = {
    "vstring_en": "patches/full-en-3219598.json",
    "vstring_id": "patches/full-id-3219598.json",
    "static_ui_en": "patches/static-ui-en-3219598.json",
    "static_ui_id": "patches/static-ui-id-3219598.json",
}
RE_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
RE_TAG = re.compile(r"</?[A-Za-z][A-Za-z0-9_-]*(?:=[^<>]*)?>")
RE_BRACE = re.compile(r"\{[^{}]+\}")
RE_PRINTF = re.compile(r"%(?:\d+\$)?[+-]?(?:\d+)?(?:\.\d+)?[sdfuxXeEgG]")
# Heuristic markers for common UTF-8/legacy-codepage mojibake. These are
# review signals only; they do not prove corruption.
RE_SUSPECT_ENCODING = re.compile(r"(?:ΓÇ|â€|Ã[\u0080-\u00BF]|Â[\u0080-\u00BF]|ï»¿|∩╝|┼|╬|\ufffd)")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_commit(root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _load_dictionary(path: Path) -> tuple[dict[str, str], dict[str, Any]]:
    duplicate_keys: list[str] = []

    def object_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for key, value in pairs:
            if key in obj:
                duplicate_keys.append(key)
            obj[key] = value
        return obj

    with path.open("r", encoding="utf-8-sig") as stream:
        raw = json.load(stream, object_pairs_hook=object_hook)

    if not isinstance(raw, dict):
        raise ValueError("top-level JSON value must be an object")

    entries: dict[str, str] = {}
    non_string_values: list[str] = []
    for key, value in raw.items():
        if not isinstance(key, str):
            non_string_values.append(str(key))
            continue
        if key.startswith("_"):
            continue
        if isinstance(value, str):
            entries[key] = value
        else:
            non_string_values.append(key)

    suspect_encoding_keys = [
        key for key, value in entries.items() if RE_SUSPECT_ENCODING.search(value)
    ]
    details = {
        "top_level_fields": len(raw),
        "entry_count": len(entries),
        "empty_values": sum(not value.strip() for value in entries.values()),
        "duplicate_json_keys": sorted(set(duplicate_keys)),
        "non_string_values": non_string_values,
        "cjk_values": sum(bool(RE_CJK.search(value)) for value in entries.values()),
        "suspect_encoding_value_count": len(suspect_encoding_keys),
        "suspect_encoding_sample_keys": suspect_encoding_keys[:40],
    }
    return entries, details


def _token_signature(value: str) -> dict[str, Any]:
    return {
        "tags": sorted(Counter(RE_TAG.findall(value)).items()),
        "braces": sorted(Counter(RE_BRACE.findall(value)).items()),
        "printf": sorted(Counter(RE_PRINTF.findall(value)).items()),
        "pipes": value.count("|"),
    }


def audit_source(source_root: Path) -> dict[str, Any]:
    root = source_root.expanduser().resolve()
    report: dict[str, Any] = {
        "schema": 1,
        "audited_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_root": str(root),
        "source_commit": _git_commit(root),
        "expected_baseline": "3219598",
        "license": {"path": "LICENSE", "mit_detected": False},
        "files": {},
        "comparisons": {},
        "errors": [],
        "warnings": [],
    }

    license_path = root / "LICENSE"
    if license_path.is_file():
        license_text = license_path.read_text(encoding="utf-8", errors="replace")
        report["license"]["mit_detected"] = "MIT License" in license_text
        report["license"]["sha256"] = _sha256(license_path)
        if not report["license"]["mit_detected"]:
            report["warnings"].append("Root LICENSE does not contain the exact 'MIT License' heading.")
    else:
        report["errors"].append("Root LICENSE file is missing.")

    dictionaries: dict[str, dict[str, str]] = {}
    for name, relative_path in EXPECTED_FILES.items():
        path = root / relative_path
        if not path.is_file():
            report["errors"].append(f"Missing required dictionary: {relative_path}")
            continue
        try:
            entries, details = _load_dictionary(path)
            dictionaries[name] = entries
            report["files"][name] = {
                "path": relative_path,
                "size_bytes": path.stat().st_size,
                "sha256": _sha256(path),
                **details,
            }
            if details["duplicate_json_keys"]:
                report["warnings"].append(
                    f"{relative_path} contains duplicate JSON keys."
                )
            if details["empty_values"]:
                report["warnings"].append(
                    f"{relative_path} contains {details['empty_values']} empty translation values."
                )
            if details["non_string_values"]:
                report["warnings"].append(
                    f"{relative_path} contains non-string dictionary values."
                )
            if details["suspect_encoding_value_count"]:
                report["warnings"].append(
                    f"{relative_path} contains {details['suspect_encoding_value_count']} values "
                    "with possible encoding-corruption markers; review before editing."
                )
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            report["errors"].append(f"Cannot parse {relative_path}: {exc}")

    for family, en_name, id_name in (
        ("vstring", "vstring_en", "vstring_id"),
        ("static_ui", "static_ui_en", "static_ui_id"),
    ):
        if en_name not in dictionaries or id_name not in dictionaries:
            continue
        en = dictionaries[en_name]
        ident = dictionaries[id_name]
        en_keys, id_keys = set(en), set(ident)
        shared = en_keys & id_keys
        en_only = en_keys - id_keys
        id_only = id_keys - en_keys
        signature_mismatches = 0
        sample_mismatches: list[str] = []
        mismatch_details: list[dict[str, Any]] = []
        category_mismatch_counts: Counter[str] = Counter()
        component_names = ("tags", "braces", "printf", "pipes")
        for key in sorted(shared):
            en_sig = _token_signature(en[key])
            id_sig = _token_signature(ident[key])
            different_components = [
                name for name in component_names if en_sig[name] != id_sig[name]
            ]
            if different_components:
                signature_mismatches += 1
                category_mismatch_counts.update(different_components)
                if len(sample_mismatches) < 12:
                    sample_mismatches.append(key)
                mismatch_details.append({
                    "key": key,
                    "english": en[key][:500],
                    "indonesian": ident[key][:500],
                    "different_components": different_components,
                    "english_signature": en_sig,
                    "indonesian_signature": id_sig,
                })
        report["comparisons"][family] = {
            "english_count": len(en),
            "indonesian_count": len(ident),
            "shared_keys": len(shared),
            "missing_from_indonesian": len(en_only),
            "extra_in_indonesian": len(id_only),
            "token_signature_mismatches": signature_mismatches,
            "token_mismatch_sample_keys": sample_mismatches,
            "token_mismatch_category_counts": {
                name: category_mismatch_counts.get(name, 0)
                for name in component_names
            },
            "token_mismatch_details": mismatch_details,
            "missing_key_sample": sorted(en_only)[:12],
            "extra_key_sample": sorted(id_only)[:12],
        }
        if en_only or id_only:
            report["warnings"].append(
                f"{family}: English and Indonesian key sets are not identical."
            )
        if signature_mismatches:
            report["warnings"].append(
                f"{family}: signature differences need review; see per-category counts and examples."
            )

    report["status"] = "ERROR" if report["errors"] else (
        "AUDIT_COMPLETE_WITH_WARNINGS" if report["warnings"] else "AUDIT_COMPLETE"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit Ruza-Lang EN/ID dictionaries (read-only).")
    parser.add_argument(
        "--source-root",
        required=True,
        help="Path to a local notnedar/ruza-lang repository checkout.",
    )
    parser.add_argument(
        "--report",
        help="Optional output JSON path. Default: reports/translation-source-audit-<UTC>.json",
    )
    args = parser.parse_args()

    source_root = Path(args.source_root)
    if not source_root.is_dir():
        print(f"ERROR: source directory not found: {source_root}", file=sys.stderr)
        return 2

    report = audit_source(source_root)
    if args.report:
        report_path = Path(args.report)
    else:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        report_path = Path(__file__).resolve().parent.parent / "reports" / f"translation-source-audit-{stamp}.json"

    try:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError as exc:
        print(f"ERROR: cannot write report: {exc}", file=sys.stderr)
        return 2

    print(f"Status: {report['status']}")
    print(f"Source: {report['source_root']}")
    print(f"Commit: {report['source_commit'] or 'unavailable'}")
    print(f"Report: {report_path.resolve()}")
    for name, info in report["files"].items():
        print(
            f"{name}: {info['entry_count']} entries, "
            f"{info['size_bytes']} bytes, SHA-256 {info['sha256']}"
        )
        if info["suspect_encoding_value_count"]:
            print(
                f"  possible-encoding-markers={info['suspect_encoding_value_count']} "
                f"sample-keys={info['suspect_encoding_sample_keys'][:12]}"
            )
    for family, data in report["comparisons"].items():
        categories = data["token_mismatch_category_counts"]
        print(
            f"{family}: EN={data['english_count']} ID={data['indonesian_count']} "
            f"shared={data['shared_keys']} missing-ID={data['missing_from_indonesian']} "
            f"extra-ID={data['extra_in_indonesian']} "
            f"signature-mismatches={data['token_signature_mismatches']} "
            f"(tags={categories['tags']}, braces={categories['braces']}, "
            f"printf={categories['printf']}, pipes={categories['pipes']})"
        )
    for warning in report["warnings"]:
        print(f"WARNING: {warning}")
    for error in report["errors"]:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
