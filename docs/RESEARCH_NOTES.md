# Research Notes — TC Compatibility

**Audit date:** 2026-11-30  
**Target:** Windows PC, Taiwan / Traditional Chinese client  
**Status:** Installation inventory completed; resource-format feasibility is in progress.

## 1. Reference repository audit

Only the following two repositories are used as project references.

### 1.1 Lani27/azur-promilia-english-patch

- Repository: https://github.com/Lani27/azur-promilia-english-patch
- The README identifies the Japanese PC client and uses JP-specific executable/path assumptions.
- Its English text catalog and contributor workflow can inform terminology, context, placeholder handling, and review practices.
- Its payloads and target metadata are not evidence of compatibility with the Taiwan client.
- Its license is marked `Other`; do not reuse code or translation data without confirming permission.

### 1.2 notnedar/ruza-lang

- Repository: https://github.com/notnedar/ruza-lang
- The project demonstrates a desktop patcher architecture and patterns for client/build detection, SHA-256 validation, backup/restore, translation-pack validation, and rollback.
- Its current patch engine contains JP-specific paths and package metadata. Those values must not be copied as TC facts.
- It declares the MIT License. The UnityFS/UnityCN parsing logic ported into this project is attributed in `src/formats/THIRD_PARTY_NOTICES.md`.

## 2. Local TC installation inventory

The user ran the read-only diagnostic against:

`E:\AzurPromilia_TC`

Observed layout:

```text
E:\AzurPromilia_TC
└── AzurPromilia_TC_game
    ├── AzurPromilia.exe
    └── AzurPromilia_Data
        ├── resources.assets
        ├── sharedassets0.assets
        ├── globalgamemanagers
        ├── globalgamemanagers.assets
        ├── .res
        │   ├── raw_base_package/BundleFiles
        │   └── default_package/BundleFiles
        └── StreamingAssets/.res
            ├── default_package
            └── static_package
```

Inventory of `.r` resources:

| Folder | Count |
|---|---:|
| `.res/raw_base_package/BundleFiles` | 19 |
| `.res/default_package/BundleFiles` | 534 |
| `StreamingAssets/.res/default_package` | 9,265 |
| `StreamingAssets/.res/static_package` | 3 |
| **Total** | **9,821** |

The diagnostic inspected names, sizes, and timestamps only. It did not parse or change resource contents.

## 3. Header observations

The user supplied 32-byte hexadecimal samples from files in:

- `.res/default_package/BundleFiles`
- `StreamingAssets/.res/default_package`
- `StreamingAssets/.res/static_package`

The visible prefix is `UnityFS\0`, followed by format version 8 and two null-terminated version strings (`5.x.x` and `0.0.0`).

An earlier manual command read the following numeric fields from fixed offset 32. That was incorrect because the UnityFS header has variable-length, null-terminated version strings. Therefore the previously printed values for declared size, compressed/uncompressed table sizes, and flags are **invalid and must not be used**. The parser reads the strings first and then advances through the fields.

The `.res/raw_base_package/BundleFiles` samples have different visible prefixes (including `CPMV`, `CDPH`, and `01 00 00 00 ...`). Their format is not identified yet. Do not classify them as encrypted or compressed without additional evidence.

## 4. UnityFS / UnityCN feasibility

The `notnedar/ruza-lang` reference contains a UnityFS/UnityCN parser and the public constants:

- key: `z4l23bh5#35h&321`
- signature: `#$manjuuunity*!@`

This repository contains a read-only Python port for feasibility testing. The values are treated as a **JP-reference hypothesis**, not as confirmed TC constants. The probe must positively validate the signature check against one real file from the user's TC installation before the hypothesis can be considered applicable to that file.

A successful header check would establish only that the supplied key/signature pair validates that specific bundle's UnityCN header. It would not prove that every TC bundle uses the same values, identify text assets by itself, establish permission to redistribute game data, or demonstrate that modifying/repacking a bundle is supported.

A failed check may mean the hypothesis does not apply to TC, the file has a different wrapper/format, or the parser's assumptions need correction. It is not a reason to guess or brute-force other values.

## 5. Current code and test status

- `src/formats/unitycn.py`: read-only UnityFS/UnityCN parser ported from the MIT-licensed `notnedar/ruza-lang` implementation.
- `scripts/probe_unitycn_bundle.py`: reads one selected bundle and writes a JSON feasibility report under the project `reports/` directory.
- `tests/test_unitycn.py`: synthetic tests for AES-128, LZ4, cipher substitution, and a synthetic UnityCN bundle.
- `scripts/inspect_tc_installation.py`: read-only installation inventory.

The unit tests use synthetic data. They have not validated a real TC bundle. No project code currently patches, re-encrypts, replaces, or writes game resources.


## 5.1 First real TC bundle probe — positive header/table validation

On 2026-11-30, the user ran the read-only probe against:

`AzurPromilia_Data/.res/default_package/BundleFiles/0190eqjejm6lqimprbza.r`

Console result:

- Parse: **SUCCEEDED**
- Unity player version string: `5.x.x`
- Unity engine version string: `0.0.0`
- Block count: 2
- Directory entry count: 1
- Probe option: `--no-peek`

This is a positive, user-reported result: the JP-reference UnityCN key/signature pair passed the signature check for this one TC bundle, and the parser could decode and parse its UnityFS block-information table. It does **not** establish that all TC packages use the same pair. Because `--no-peek` was used, the probe did not read/decrypt/decompress the payload data blocks; full data-block handling remains unverified against real TC content.

The generated report is `reports/unitycn-probe-20261130T121434Z.json` in the user's local clone. Its directory-entry name and block metadata should be reviewed before classifying the bundle contents.

Next validation:

1. Review that JSON report locally.
2. Probe a second sample from `StreamingAssets/.res/default_package` (for example `006iwep27zienxygbz9ziw.r`) with the small block preview enabled.
3. Compare the results. Do not generalize one successful file to every package or every build.

## 6. Next action

Run this from CMD at the repository root:

```cmd
scripts\probe-unitycn-bundle.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\default_package\BundleFiles\0190eqjejm6lqimprbza.r" --no-peek
```

Share the console result and the generated `reports\unitycn-probe-*.json` (redact personal paths if needed). The next decision depends on that evidence:

- If the parser validates the bundle, record the exact file hash and successful result, then test a second sample from a different resource folder to avoid overgeneralizing.
- If validation fails, examine the header and offsets against the reference parser and report the failure category. Do not infer or search for additional secret values.

## 7. Project boundaries

1. TC-first detection; reject JP, CN, and unknown clients until explicitly supported.
2. Build-specific compatibility; never infer TC support from JP package revisions.
3. Keep original assets and proprietary material out of the repository.
4. Do not implement process injection, memory modification, integrity spoofing, authentication/DRM/anti-cheat bypass, or other security-control evasion.
5. If no permitted file-based localization method exists, evaluate a non-invasive translation overlay instead.
