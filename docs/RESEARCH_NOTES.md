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

## 8. Translation source audit — EN / ID only

The project language scope is now fixed to English (`en`) and Bahasa Indonesia (`id`) only.

### 8.1 Ruza-Lang — initial reusable dictionary candidate

- Repository: https://github.com/notnedar/ruza-lang
- The root `LICENSE` contains the MIT License, copyright 2026 Ruza-Lang Contributors. Preserve the notice when reusing repository material.
- Human-readable candidate files: `patches/full-en-3219598.json`, `patches/full-id-3219598.json`, `patches/static-ui-en-3219598.json`, and `patches/static-ui-id-3219598.json`.
- Its contributor guide describes 76,180 VStringPool strings and 3,135 Static UI labels in the baseline dictionaries. The project README additionally reports later support for JP resource revisions `r3273851`, `r3273853`, and `r3283940`; the editable JSON filenames still say `3219598`, so later compiled payloads must not be mistaken for proof that the old editable dictionaries contain every later entry.
- Its build/validation scripts provide QA patterns for placeholders, brace tokens, printf tokens, gender separators/pipes, rich-text tags, and missing translations.
- These dictionaries are a source corpus only. Their JP numeric IDs, static keys, bundle metadata, and offsets are not TC mappings.

### 8.2 Lani27 — context and terminology reference

- Repository: https://github.com/Lani27/azur-promilia-english-patch
- GitHub reports license `Other` / `NOASSERTION`; the current root tree has no LICENSE file. Do not copy or redistribute its catalogs or hosted language packs without permission.
- Its current README/kit documents a JP-side English catalog of 72,190 entries for content revision `3273853`; the translator kit includes Japanese source, English reference, context, and target fields.
- Its live `languages.json` lists Indonesian pack `20261130-ui.1`, revision 8, size 10,179,688 bytes, SHA-256 `08035cdc77d668d3e5a3354268db1b445543c462f1b6d854ef0ba4445fba57d5`, minimum patcher `0.6.18`.
- English is distributed separately through the channel's English data archive. The channel metadata lists JP package revisions: `default_package=3273853`, `raw_base_package=3273853`, `raw_nostreaming_package=3219598`, `raw_streaming_package=3273853`, `static_package=3075915`.
- These are JP baselines and are not evidence of TC package compatibility.

### 8.3 Integration rule

Ruza-Lang is the initial candidate for reusable EN/ID dictionary content because it exposes both language dictionaries under an MIT root license. Lani27 is the preferred context/terminology comparison source, subject to permission for reuse. No translation corpus has been copied into Patcher-AP yet.

Before import, the TC audit must identify actual text-bearing assets and verify matches using stable IDs/hashes, source strings, placeholder/tag signatures, build metadata, and duplicate/conflict checks. Only high-confidence TC matches may enter `translations/tc/en.json` or `translations/tc/id.json`; ambiguous entries remain excluded.

Keep upstream source manifests separate from generated TC mappings. Record upstream commit, source path, license, file SHA-256, and baseline for every imported dictionary. Do not embed game assets or unlicensed translation data in the repository.

### 8.4 Next validation

1. Clone `notnedar/ruza-lang` outside the Patcher-AP working tree, then run `python scripts/audit_translation_source.py --source-root "..\\ruza-lang-reference"` to verify its four JSON dictionaries and MIT notice.
2. Continue the read-only real-TC data-block preview and identify the first text-bearing resource.
3. Compare a bounded sample of TC source strings with EN/ID source dictionaries and report exact/normalized/missing/ambiguous counts.
4. Do not begin repacking or file modification until TC mapping and a permitted method are demonstrated.

## 5.2 Second real TC bundle probe — data block read/decompression succeeded

On 2026-11-30, the user ran the read-only probe against:

`AzurPromilia_Data/StreamingAssets/.res/default_package/006iwep27zienxygbz9ziw.r`

Observed report values:

- Physical input size: **5,225,698 bytes**
- UnityFS declared size: **2,832,924 bytes**
- Parse: **SUCCEEDED**
- Block count: **71**
- Directory entries: **2**
- Block 0 read/decompression: **SUCCEEDED**, resulting in **131,072 bytes**
- Directory names:
  - `CAB-027a0f896bb06650ade9254a5c40b588` — 11,652 bytes
  - `CAB-027a0f896bb06650ade9254a5c40b588.resS` — 9,281,536 bytes

This advances validation beyond header/table parsing: one real data block was read and decompressed. It still does not identify a translation table or validate all 71 data blocks. The 64-byte preview starts with binary/zero-heavy bytes. The earlier `possibly-utf16le` classification came from an overly permissive heuristic and must not be treated as evidence of text. The probe now uses a more conservative UTF-16 heuristic and reports total compressed/decompressed block sizes, stored-data bounds, directory offsets, and directory-range checks.

**Unresolved structural discrepancy:** the header-declared size (2,832,924) is 2,392,774 bytes smaller than the physical file (5,225,698). This may reflect trailing/wrapped data or a parser/layout assumption that needs validation; no explanation is assumed yet. Re-run the updated probe to collect block totals and range checks. Do not use the bundle for any patching decision until the discrepancy is understood.

## 5.3 Actual source dictionary audit — Ruza-Lang

The user ran `scripts/audit_translation_source.py` against local Ruza-Lang checkout commit:

`3f4a225636547fdb1dcd87df292ba8711cbf80ab`

Observed results:

| Dictionary | Entries | Bytes |
|---|---:|---:|
| VStringPool EN | 76,181 | 6,922,806 |
| VStringPool ID | 76,181 | 7,420,790 |
| Static UI EN | 3,135 | 136,786 |
| Static UI ID | 3,135 | 144,993 |

SHA-256 values:

- `full-en-3219598.json`: `327199b31ea826ec523c6edddb1b0b464772f5f673e6ecbb4fcaf845e016a003`
- `full-id-3219598.json`: `3547f06ef49bd70c829469808f19c8edc76f53968eef01802a7d58a83c5dd32e`
- `static-ui-en-3219598.json`: `001ba0a05cc4012a85f7b6ca0fbb2a22f79c648ade9c97ac60df56632ace9ced`
- `static-ui-id-3219598.json`: `cdc076c434bc005899fd9718eed8c687b1fc076386071992060be9825de9dc6f`

The audit detected the MIT root license and identical EN/ID key sets for both dictionary families (zero missing or extra keys). Static UI has zero placeholder/tag/pipe signature mismatches. VStringPool has **67** such signature mismatches among 76,181 shared keys (approximately **0.088%**). These are warnings, not confirmed translation defects; inspect the examples and classify legitimate differences versus broken placeholders/tags before import.

The audit utility now records up to 20 detailed VStringPool mismatch examples (key, EN/ID text, and signature breakdown) so these can be reviewed. The user must rerun it after pulling the latest project commit to generate that expanded report.


## 5.4 Follow-up measurements — 2026-11-30

The user reran the updated probe against `StreamingAssets/.res/default_package/006iwep27zienxygbz9ziw.r`.

Observed console values:

- Compressed block total: **2,832,364 bytes**
- Decompressed block total: **9,293,188 bytes**
- UnityFS declared size: **2,832,924 bytes**
- Physical file size: **5,225,698 bytes**
- Physical bytes beyond declared UnityFS boundary: **2,392,774 bytes**

The two directory entry sizes sum to:

`11,652 + 9,281,536 = 9,293,188 bytes`

This exactly matches the sum of decompressed block sizes. The compressed block total is 560 bytes below the declared bundle size. These arithmetic relationships are strong internal-consistency evidence for the block table and directory-size interpretation. They do not explain the 2,392,774 physical bytes beyond the declared bundle boundary.

The probe was extended to fingerprint (not export) the trailing region with its offset, length, SHA-256, and first 32 bytes in hex. Re-run it after pulling the new commit before drawing a conclusion about the trailing bytes.

## 5.5 Updated EN/ID audit status

The user reran the source audit against the same Ruza-Lang commit `3f4a225636547fdb1dcd87df292ba8711cbf80ab`. Counts and SHA-256 values were unchanged. It still reports 67 VStringPool token-signature mismatches and zero Static UI mismatches. The latest report is:

`reports/translation-source-audit-20261130T123232Z.json`

The latest audit code includes examples for the first 20 mismatch keys. The user's console output is only the summary; inspect the JSON report to classify those examples.


## 5.6 User rerun and mismatch interpretation — 2026-11-30

The user reran the diagnostic suite and reported **20/20 tests passing** on the then-current commit. The UnityCN probe again parsed the same TC sample and reported 71 blocks, 2 directory entries, 2,832,364 compressed block bytes, and 9,293,188 decompressed block bytes. The generated report was `reports/unitycn-probe-20261130T123543Z.json`; it predates the latest trailing-region fingerprint console output, so it does not yet contain the new trailing-region fingerprint fields.

The user submitted the complete translation audit summary and its first 20 mismatch details. These examples show many tag differences involving `<ruby=...>...</ruby>` wrappers. Such differences are not automatically broken placeholders. A direct English-versus-Indonesian tag comparison may flag valid language-specific treatment. Ruza-Lang's own translation QA compares a target translation to the Japanese source string for the same key; that original JP source is the appropriate baseline for determining required tags.

Several Indonesian values in the sample also contain suspicious sequences (e.g. `ΓÇª`, `∩╝`, `Y┼ì`). These should be checked against the raw UTF-8 dictionary and original source/context. Do not perform automatic character replacement.

The latest source-audit script now:
- reports all mismatch keys (not only the first 20);
- breaks signature differences into tags, braces, printf tokens, and pipes;
- reports possible encoding-corruption markers as a separate heuristic;
- does not modify the dictionaries.

The latest bundle probe now prints a SHA-256 fingerprint and 32-byte preview for data beyond the UnityFS declared boundary. A new probe run is required to capture that fingerprint. Do not treat the extra bytes as corruption or as a known format until their fingerprint and structure are reviewed.

## 5.7 Trailing region identified as a second UnityFS candidate — 2026-11-30

The user's probe against `StreamingAssets/.res/default_package/006iwep27zienxygbz9ziw.r` reported:

- First bundle declared size: **2,832,924 bytes**.
- Physical file size: **5,225,698 bytes**.
- Bytes after the first bundle boundary: **2,392,774 bytes**.
- The first 32 trailing bytes begin with hex `556e697479465300`, which decodes to the exact ASCII signature `UnityFS\0`.
- The trailing-region SHA-256 is `55e060a9b88302b3e30aeeb23f61c0e98dcba9e2da5c3639f8c83cefa7c509f4`.

This is strong evidence that the file contains a second UnityFS bundle concatenated immediately after the first one. It is not yet confirmed until the parser can successfully parse a bundle at explicit base offset `2,832,924` and validate its own header, block table, and data block.

The parser already supports `base_off`; the CLI now exposes it as `--base-offset` (decimal or `0x`-prefixed hexadecimal). The CLI forwards the exact offset to the read-only parser. New synthetic tests verify parsing and reading both blocks when a valid bundle is prefixed by unrelated bytes, and reject negative offsets.

Next command, from the Patcher-AP root:

```cmd
scripts\probe-unitycn-bundle.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\StreamingAssets\.res\default_package\006iwep27zienxygbz9ziw.r" --base-offset 2832924 --peek-block 0 --peek-max-bytes 64
```

The next report should show whether the second bundle parses independently. If it succeeds, inspect its own size, block totals, directory entries, and whether it has further trailing data. Do not infer that the second bundle is necessarily text-bearing solely from the `UnityFS` signature.
## 5.8 Second appended UnityFS bundle parsed successfully — 2026-11-30

The user pulled commit `cf1c2219637c6afc95aae77ec15e34a189d3e606`; all **23 unit tests passed** (the actual suite count is 23, not the previously estimated 22).

The read-only probe was then run against `006iwep27zienxygbz9ziw.r` at explicit base offset `2,832,924`. It reported:

- Parse: **SUCCEEDED**
- Base offset: **2,832,924**
- Unity player / engine strings: `5.x.x` / `0.0.0`
- Blocks: **2**
- Directory entries: **2**
- Compressed block total: **134,318 bytes**
- Decompressed block total: **213,856 bytes**
- Bundle declared size: **134,558 bytes**
- Remaining physical bytes: **2,258,216 bytes**
- First 32 bytes of remaining region begin with `UnityFS\0`.

This confirms a second UnityFS bundle can be parsed at the exact end of the first bundle. Its declared end is:

`2,832,924 + 134,558 = 2,967,482`

The next trailing region begins at offset **2,967,482** and also begins with `UnityFS\0`, which is a candidate third concatenated bundle. This must be confirmed by parsing at that offset. The report generated by the user is `reports/unitycn-probe-20261130T124816Z.json`.

Next command:

```cmd
scripts\probe-unitycn-bundle.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\StreamingAssets\.res\default_package\006iwep27zienxygbz9ziw.r" --base-offset 2967482 --peek-block 0 --peek-max-bytes 64
```

Do not assume the chain ends after three bundles. Continue only when the previous bundle parses and its exact declared end has a `UnityFS\0` signature. Stop on a non-signature, invalid header, impossible size, or parse failure; do not search arbitrary offsets or guess keys.

The second bundle's directory names, offsets, and sizes should be read from the JSON report before deciding what asset structures to inspect. A successful second-bundle parse is not yet evidence of localization text.
## 9. Reference implementation audit and TC adaptation

On 2026-11-30, the existing Ruza-Lang implementation was inspected beyond its README, including `src/patch_engine.rs`, `src/crypto_lz4.rs`, `tools/unitycn-lib.mjs`, `tools/vstring-patcher.mjs`, `tools/static-text-patcher.mjs`, `tools/validate-pack.mjs`, `tools/verify-resources.mjs`, and `tools/build-id-payloads.mjs`.

Reusable engineering patterns:
- UnityCN/LZ4 parsing and block layout (already ported read-only into `src/formats/unitycn.py`, with MIT attribution).
- Structural discovery of VStringPool by validating the mmap-decoded header and section metadata rather than trusting a hardcoded filename.
- Static UI discovery by scanning UnityFS bundles and confirming the serialized asset identity, rather than assuming one `.r` filename.
- EN/ID pack validation, placeholder/tag checks, exact dictionary keys, SHA-256 manifests, backup/state tracking, round-trip verification, and rollback safeguards.
- Exact-size compression and block-budget coordination are valuable later techniques, but only after TC object locations and byte budgets have been proven.

JP-specific implementation values that must not be transplanted:
- `AzurPromiliaJP_Data` paths and exact filenames.
- JP client version/build GUID, resource revisions, original/patched SHA allowlists.
- `STATIC_UI_CAB_NAME` and all known JP CAB IDs.
- VStringPool JP ID spans and the hardcoded span repacking ranges.
- Static UI fixed sub-bundle offset/size and MonoBehaviour object offsets.
- JP font bundle IDs/names and font payload assumptions.

Adaptation decisions are documented in `docs/REFERENCE_ADAPTATION_PLAN.md`.

## 9.1 One-command UnityFS chain scanner

To avoid repeatedly asking the user to manually calculate and probe each following offset, the repository now includes:

- `scripts/scan_unityfs_chain.py` — read-only scanner that begins at offset zero, parses a bundle, advances exactly by its declared size, and continues only when that exact boundary begins with `UnityFS\0`.
- `scripts/scan-unityfs-chain.cmd` — CMD wrapper.
- `tests/test_unityfs_chain.py` — synthetic tests for two- and three-bundle chains, trailing data, parse errors, and scan limits.

The scanner emits each parsed bundle's offset, declared size, end offset, block totals, directory names/offsets/sizes/flags, and range checks. It stops at the first boundary that does not contain UnityFS, a parse error, or the configured bundle limit. It does not search arbitrary offsets, brute-force keys, or write to the game file.

After the previous 23-test pass reported by the user, six new synthetic chain-scanner tests were added. The expected suite count is now **29**, pending confirmation on the user's Windows machine.

Recommended next command from CMD:

```cmd
cd /d E:\AzurPromilia_TC\Patcher-AP
git pull origin main
python -m unittest discover -s tests -v
scripts\scan-unityfs-chain.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\StreamingAssets\.res\default_package\006iwep27zienxygbz9ziw.r"
```

The scanner output and single JSON report should reveal whether there are further concatenated bundles and list all inner directory entries. That replaces manual `--base-offset` iteration for this file.

## 9.2 TC-specific next tasks

1. Inspect every sequential bundle directory from the one-command report; identify candidate CAB/SerializedFile objects.
2. Independently inspect the 19 TC `raw_base_package/BundleFiles` files using the VStringPool structural-detection pattern from Ruza-Lang. Confirm whether the 4096-byte mmap key and header layout actually match TC before treating any numeric IDs as valid.
3. Inspect the 534 TC `default_package/BundleFiles` files for Static UI identity. The JP CAB constant is not a TC result.
4. Build TC-specific source manifests and EN/ID matching reports. Keep unverified entries out.
5. Only then port writer/repack, backup/rollback, and the GUI. Patcher-AP remains read-only until an approved TC-localization method is proven.
## 9.3 TC raw_base_package VStringPool candidate probe added

The user ran scripts/scan-unityfs-chain.cmd against StreamingAssets/.res/default_package/006iwep27zienxygbz9ziw.r and reported 41 bundles parsed. Every bundle reported block=OK and directory=OK. Distribution: 23 bundles with 1 block, 2 with 2 blocks, 6 with 3 blocks, 4 with 4 blocks, 5 with 9 blocks, and 1 with 71 blocks. This completes sequential bundle enumeration for that one file; it does not identify a text-bearing asset.

New read-only diagnostic files:
- scripts/probe_vstring_candidates.py
- scripts/probe-vstring-candidates.cmd
- tests/test_vstring_candidates.py

The probe reads the 4096-byte mmap key from the user's external ruza-lang-reference/resources/mmap_key_4096.bin checkout. The key is not copied into Patcher-AP. It applies the reference XOR-map transform to small header regions, checks the VStringHashWR header at byte offset 4120, validates VStringWR section fields and table bounds, and checks up to 16 deterministic samples from the offset table and their string-length headers. It hashes candidate files for traceability.

The Ruza reference's count >= 500,000 filter is recorded as a reference heuristic only; it is not used to reject a TC candidate. RUZA_LAYOUT_CANDIDATE means the reference structure matches sampled records. It does not prove the file is the active TC VStringPool, validate every offset, establish that JP IDs match TC IDs, or establish that modifying the data is supported.

Five new synthetic tests cover a valid structure, wrong key, short input, invalid sampled offset, and empty-directory scan. Expected test suite count is now 34 (29 previous tests plus 5 new tests); confirmation on the user's Windows checkout is pending.

Next CMD command:

```cmd
scripts\probe-vstring-candidates.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\raw_base_package\BundleFiles" "E:\AzurPromilia_TC\ruza-lang-reference"
```

Review the candidate count and JSON report before deciding whether to implement a complete read-only VString table validator. No candidate result should trigger extraction, repacking, or game-file modification automatically.