# Patcher-AP

A Windows PC EN/ID localization research project for **Azur Promilia — Taiwan / Traditional Chinese (TC) client**.

> **Status: compatibility research.** This repository does not yet provide a working game patch. The current tools are read-only diagnostics and synthetic-data tests.

## Objective

Develop a selectable **English (`en`) / Bahasa Indonesia (`id`)** experience for an existing Taiwan PC installation. These are the only target languages. The project is TC-first; it does not assume that a Japanese (JP) patch or its resource identifiers can be applied to the Taiwan client.

## Confirmed local installation snapshot

The initial inspection was run against \`E:\AzurPromilia_TC\` on 2026-11-30.

- Game directory: \`AzurPromilia_TC_game\`
- Unity data directory: \`AzurPromilia_Data\`
- Main executable: \`AzurPromilia.exe\`
- Resource folders found:
  - \`.res/raw_base_package/BundleFiles\`: 19 \`.r\` files
  - \`.res/default_package/BundleFiles\`: 534 \`.r\` files
  - \`StreamingAssets/.res/default_package\`: 9,265 \`.r\` files
  - \`StreamingAssets/.res/static_package\`: 3 \`.r\` files
- Total in those four folders: **9,821 \`.r\` files**.
- Sample files from the latter three folders begin with the \`UnityFS\0\` signature and report format version 8 in their visible header.

These facts identify the local folder layout and an outer container signature. They do **not** establish the UnityCN key/signature, the identity of every resource file, the location of localization tables, or a supported way to modify game content.

## Reference repositories

The project uses only these two repositories as its technical references:

1. [Lani27/azur-promilia-english-patch](https://github.com/Lani27/azur-promilia-english-patch) — reference for the existing English translation workflow, text catalog organization, terminology, and context. It targets the JP PC client, so its executable paths, build metadata, and patch payloads are not assumed to be TC-compatible. Its license is marked \`Other\`; do not copy its code or translation data without checking permissions.
2. [notnedar/ruza-lang](https://github.com/notnedar/ruza-lang) — reference for desktop-patcher architecture and technical patterns. Its published patch engine also contains JP-specific target metadata. The UnityFS/UnityCN reader in this repository is attributed in [third-party notices](src/formats/THIRD_PARTY_NOTICES.md) and is used only for read-only feasibility research.

No other Azur Promilia repository is treated as a project reference.

## Engineering principles

- Detect the Taiwan client and its build before taking any action.
- Treat unknown builds and unknown file states as unsupported; fail closed.
- Keep project-authored translation data separate from patcher code.
- Back up every file before any future supported change and verify restoration.
- Use SHA-256 validation, atomic writes, clear logs, dry-run, and rollback for any approved file operation.
- Never overwrite user changes or unknown third-party modifications.
- Do not distribute original game assets or proprietary material without permission.
- Do not inject into the game process, modify memory, disable or bypass anti-cheat, authentication, DRM, or integrity controls, or disguise modifications to defeat checks.

If a supported localization method cannot be established without bypassing a game security or integrity mechanism, the project must use a non-invasive overlay or another permitted approach instead.

## Repository layout

- \`scripts/\` — CMD wrappers and read-only diagnostics.
- \`src/formats/\` — read-only UnityFS/UnityCN parsing code.
- \`tests/\` — synthetic unit tests; no real game files are embedded.
- \`docs/\` — research findings and technical decisions.
- \`translations/\` — project-authored English catalog (not started).

## Commands (run from the repository root in CMD)

### 1. Inspect the TC installation

\`\`\`cmd
scripts\inspect-tc-installation.cmd "E:\AzurPromilia_TC"
\`\`\`

Python equivalent:

\`\`\`cmd
python scripts\inspect_tc_installation.py --game-root "E:\AzurPromilia_TC"
\`\`\`

### 2. Probe one UnityFS/UnityCN bundle

Use a single file from the local installation. Start with header/directory parsing and skip the optional block preview:

\`\`\`cmd
scripts\probe-unitycn-bundle.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\default_package\BundleFiles\0190eqjejm6lqimprbza.r" --no-peek
\`\`\`

Python equivalent:

\`\`\`cmd
python scripts\probe_unitycn_bundle.py --file "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\default_package\BundleFiles\0190eqjejm6lqimprbza.r" --no-peek
\`\`\`

The key/signature from \`ruza-lang\` is only a **JP-reference hypothesis** until the probe positively validates it against a real TC file. A failed check is not proof that a file is not UnityFS.

### 3. Scan all sequential UnityFS bundles in one `.r` file

Use the chain scanner instead of manually probing each discovered offset:

```cmd
scripts\scan-unityfs-chain.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\StreamingAssets\.res\default_package\006iwep27zienxygbz9ziw.r"
```

It advances only to the exact declared end of each successfully parsed bundle, checks whether the next byte boundary starts with `UnityFS\0`, and prints each bundle's directory entries and bounds. It is read-only and writes one JSON report under `reports\`. It stops at the first non-UnityFS boundary, failed parse, or safety cap; it does not scan arbitrary offsets or brute-force values.

### 4. Audit external EN/ID translation dictionaries

The source checkout must stay outside Patcher-AP so upstream files are not accidentally committed:

```cmd
cd /d E:\AzurPromilia_TC
if not exist "ruza-lang-reference\.git" git clone --depth 1 https://github.com/notnedar/ruza-lang.git "ruza-lang-reference"
cd /d E:\AzurPromilia_TC\Patcher-AP
git pull origin main
python scripts\audit_translation_source.py --source-root "..\ruza-lang-reference"
```

The audit is read-only. It checks the four EN/ID JSON dictionaries, source hashes, JSON key integrity, EN/ID key coverage, categorized tag/placeholder/printf/pipe differences, possible encoding-corruption markers, and the root MIT notice. It writes a local report under `reports/`; it does not modify the source checkout or game files.

### 5. Probe TC VStringPool candidates in raw_base_package

After cloning Ruza-Lang outside this repository, run the read-only structural candidate probe:

```cmd
scripts\probe-vstring-candidates.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\raw_base_package\BundleFiles" "E:\AzurPromilia_TC\ruza-lang-reference"
```

The probe reads resources/mmap_key_4096.bin from the local Ruza-Lang checkout. It checks the reference header at byte offset 4120, validates the decoded VString section bounds, and samples up to 16 string-offset records per file. It hashes each input and writes one JSON report under reports. The 500,000-entry threshold used by Ruza is shown for comparison only; it is not used to reject a TC candidate. A candidate is not proof of TC identity or patch compatibility. Game files are read-only.

### 6. Run the synthetic test suite

\`\`\`cmd
python -m unittest discover -s tests -v
\`\`\`

The tests exercise the local parsers and scanners against synthetic data only. Passing them does not establish compatibility with every installed-game resource.

## Current milestones

1. **Installation inventory** — complete for the supplied TC installation report.
2. **Resource-format feasibility** — positive TC results on a UnityFS bundle in `StreamingAssets`: first bundle plus a second bundle at its exact declared boundary both parse; one block was read/decompressed. A third bundle candidate is indicated by the next `UnityFS` signature but not yet confirmed.
3. **Localization discovery** — identify text-bearing assets and stable localization identifiers through a permitted, read-only workflow. The reference-to-TC component mapping is documented in `docs/REFERENCE_ADAPTATION_PLAN.md`.
4. **EN/ID source audit** — identify reusable dictionaries, verify source versions and licenses; audit documented in `docs/TRANSLATION_SOURCE_AUDIT.md`.
5. **TC catalog mapping** — identify text-bearing TC resources and match source dictionaries without assuming JP IDs or offsets.
6. **Proof of concept** — test a small, isolated set only after TC mapping and a permitted method are established.
7. **Patcher architecture** — implement compatibility gates, backup, apply, and rollback only after the proof of concept is valid.
8. **Testing and release** — test supported TC builds and publish explicit limitations.

## Disclaimer

Patcher-AP is an independent community project and is not affiliated with or endorsed by the game publisher or regional operators. Review applicable terms and account risks before using third-party modifications.
