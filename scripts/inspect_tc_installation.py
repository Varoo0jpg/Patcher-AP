#!/usr/bin/env python3
"""Read-only inventory for an Azur Promilia TC Windows installation.

This script uses only the Python standard library. It does not modify game files,
read/decrypt resource contents, launch the game, or inspect process memory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path


RESOURCE_FOLDERS = (
    ".res/raw_base_package/BundleFiles",
    ".res/default_package/BundleFiles",
    "StreamingAssets/.res/default_package",
    "StreamingAssets/.res/static_package",
)
KNOWN_FILES = (
    "resources.assets",
    "sharedassets0.assets",
    "globalgamemanagers",
    "globalgamemanagers.assets",
)


def human_size(value: int) -> str:
    size = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:,.0f} {unit}" if unit == "B" else f"{size:,.2f} {unit}"
        size /= 1024
    return f"{value} B"


def exe_metadata(path: Path) -> dict[str, str | None]:
    # Standard library cannot parse Windows version resources portably.
    # Report filename, size and timestamps without opening executable contents.
    stat = path.stat()
    return {
        "name": path.name,
        "size": human_size(stat.st_size),
        "modified": dt.datetime.fromtimestamp(
            stat.st_mtime, tz=dt.timezone.utc
        ).isoformat(),
        "version_info": "Not read by this standard-library diagnostic",
    }


def inspect(game_root: Path) -> dict:
    root = game_root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"GameRoot is not a directory: {root}")

    candidate = root / "AzurPromilia_TC_game"
    if root.name.lower() == "azurpromilia_tc_game":
        game_dir = root
        install_dir = root.parent
    elif candidate.is_dir():
        game_dir = candidate.resolve()
        install_dir = root
    else:
        game_dir = root
        install_dir = root.parent

    data_dir = game_dir / "AzurPromilia_Data"
    data_dirs = [data_dir] if data_dir.is_dir() else sorted(
        p for p in game_dir.glob("*_Data") if p.is_dir()
    )

    data_report = []
    for directory in data_dirs:
        entry = {"path": str(directory), "known_files": [], "resource_folders": []}
        for filename in KNOWN_FILES:
            path = directory / filename
            entry["known_files"].append({
                "name": filename,
                "exists": path.is_file(),
                "size": human_size(path.stat().st_size) if path.is_file() else None,
            })
        for relative in RESOURCE_FOLDERS:
            folder = directory / Path(relative)
            if folder.is_dir():
                files = sorted(p for p in folder.glob("*.r") if p.is_file())
                entry["resource_folders"].append({
                    "path": relative,
                    "exists": True,
                    "r_file_count": len(files),
                    "sample_files": [
                        {"name": p.name, "size": human_size(p.stat().st_size)}
                        for p in files[:15]
                    ],
                })
            else:
                entry["resource_folders"].append({
                    "path": relative, "exists": False, "r_file_count": 0,
                    "sample_files": [],
                })
        data_report.append(entry)

    game_exes = sorted(p for p in game_dir.glob("*.exe") if p.is_file())
    launcher_exes = []
    if install_dir.is_dir():
        launcher_exes = sorted(
            p for p in install_dir.glob("*.exe")
            if p.is_file() and p.parent != game_dir
        )

    return {
        "title": "Azur Promilia TC installation inspection",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "mode": "READ-ONLY",
        "input_path": str(root),
        "game_directory": str(game_dir),
        "install_directory": str(install_dir),
        "expected_tc_game_folder_found": (root.name.lower() == "azurpromilia_tc_game")
            or candidate.is_dir(),
        "data_directories": data_report,
        "game_executables": [exe_metadata(p) for p in game_exes],
        "top_level_install_executables": [exe_metadata(p) for p in launcher_exes],
        "notes": [
            "Only directory entries, file names, sizes and timestamps were inspected.",
            "No game resource contents were parsed, decrypted, modified or replaced.",
            "A matching folder layout does not prove patch compatibility.",
            "Review this report and redact personal directory names before public sharing.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", required=True, help="Path to the installed TC game")
    parser.add_argument(
        "--output",
        default="reports/tc-install-report.json",
        help="Report output path (default: reports/tc-install-report.json)",
    )
    args = parser.parse_args()

    try:
        game_root = Path(args.game_root).expanduser()
        report = inspect(game_root)
        output = Path(args.output).expanduser().resolve()
        game_dir = Path(report["game_directory"]).resolve()
        if output == game_dir or game_dir in output.parents:
            raise ValueError("Output report must be outside the game directory.")

        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Inspection complete. No game files were changed.")
        print(f"Report: {output}")
        print(f"Data directories found: {len(report['data_directories'])}")
        print(f"Game executables found: {len(report['game_executables'])}")
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
