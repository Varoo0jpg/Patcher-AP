# Translation Source Audit — EN / ID

**Audit date:** 2026-11-30
**Target client:** Azur Promilia Windows PC, Taiwan / Traditional Chinese (TC)
**Project language scope:** English (`en`) and Bahasa Indonesia (`id`) only
**Status:** source formats and metadata audited; no translation pack has been imported into Patcher-AP yet.

## 1. Decision

Use `notnedar/ruza-lang` as the initial reusable EN/ID dictionary candidate because it publishes both English and Indonesian dictionaries in the repository and provides a root MIT license. Treat its dictionaries as a source corpus only: its numeric IDs, static UI keys, resource offsets, and package assumptions are JP-client-specific until proven against TC.

Use `Lani27/azur-promilia-english-patch` as the higher-context translation reference for terminology, Japanese source text, English reference wording, translator notes, and coverage comparison. Do not copy or redistribute its translation catalogs or hosted language packs unless permission is confirmed: GitHub reports the repository license as `Other` (`NOASSERTION`) and the current repository tree has no root LICENSE file.

This is a rights-and-compatibility decision, not a claim that Ruza's translations are already TC-compatible or newer in every data category.

## 2. Ruza-Lang candidate data

Repository: https://github.com/notnedar/ruza-lang

Root license: `MIT License`, copyright 2026 Ruza-Lang Contributors. Preserve the license and copyright notice when reusing repository material.

Relevant human-readable dictionaries in the repository tree:

| File | Purpose |
|---|---|
| `patches/full-en-3219598.json` | English VStringPool dictionary |
| `patches/full-id-3219598.json` | Indonesian VStringPool dictionary |
| `patches/static-ui-en-3219598.json` | English Static UI dictionary |
| `patches/static-ui-id-3219598.json` | Indonesian Static UI dictionary |
| `patches/canary-settings.json` / `patches/canary-settings-id.json` | Small settings/UI supplements |

The contributor guide describes the baseline dictionaries as 76,180 VStringPool strings and 3,135 Static UI labels. The README separately reports newer support for resource revisions `r3273851`, `r3273853`, and `r3283940`; however, the editable JSON filenames still identify baseline `3219598`. The newer compiled `resources/*.bin.gz` payloads and diff files must not be confused with proof that the older JSON dictionaries contain every later string.

The repo's validator and build scripts show useful QA rules: preserve placeholders, braces, printf tokens, pipes/gender splits, and Unity rich-text tags; reject missing or empty translations and check output structure. We may adapt compatible validation concepts, but TC identifiers and target offsets must be independently discovered.

## 3. Lani English / Indonesian reference data

Repository: https://github.com/Lani27/azur-promilia-english-patch

The README describes a JP PC patcher and a 72,190-entry English catalog for game content `3273853`. Its contributor kit `translator-files-20261128.7` includes Japanese source text, English reference, context, and a target field. The documented Indonesian kit has 69,512 filled targets and 2,678 pending/review entries for that kit snapshot; the contributor guide also notes later review changes, so those counts must be tied to the exact kit version.

The live `languages.json` metadata lists Bahasa Indonesia pack version `20261130-ui.1`, revision `8`, size `10,179,688` bytes, SHA-256 `08035cdc77d668d3e5a3354268db1b445543c462f1b6d854ef0ba4445fba57d5`, and minimum patcher `0.6.18`. English is delivered separately through the channel's English data archive rather than as an `en` entry in `languages.json`.

The current channel metadata identifies these JP-side package revisions: `default_package=3273853`, `raw_base_package=3273853`, `raw_nostreaming_package=3219598`, `raw_streaming_package=3273853`, and `static_package=3075915`. Those values are not TC build metadata.

Relevant sources:
- https://github.com/Lani27/azur-promilia-english-patch
- https://github.com/Lani27/azur-promilia-english-patch/blob/main/CONTRIBUTING.md
- https://github.com/Lani27/azur-promilia-english-patch/blob/main/languages.json
- https://github.com/Lani27/azur-promilia-english-patch/blob/main/channel.json

## 4. TC compatibility rule

Neither repository's JP package revisions, numeric VStringPool IDs, static UI keys, bundle names, or offsets may be applied directly to the TC installation. We must first discover TC text-bearing assets and compare:

1. stable IDs or hashes, where available;
2. source-string equality and normalized text fingerprints;
3. placeholder/tag signatures;
4. language coverage and duplicate/conflicting keys;
5. the resource's own build/version metadata.

Only entries with a verified TC mapping may enter a future TC import manifest. Unknown or ambiguous entries remain excluded; no blind ID remapping or bulk overwrite.

## 5. Planned Patcher-AP data layout

Keep source material and project-owned mapping data separate:

```text
translations/
  README.md
  source-manifests/
    ruza-lang-en.json
    ruza-lang-id.json
  tc/
    en.json
    id.json
```

The source manifests should record upstream repository, commit/tag, file, license, SHA-256, and source baseline. The `tc` files are generated only after verified TC matching. Do not commit proprietary game assets or Lani catalogs without explicit permission.

## 6. Next validation tasks

1. Obtain a local, read-only clone of `ruza-lang` outside the Patcher-AP tree and run `python scripts/audit_translation_source.py --source-root "..\\ruza-lang-reference"`. Review its JSON report, then verify any flagged entries against the upstream README, validator, and MIT notice.
2. Inspect a real TC resource payload after the current UnityCN block-preview test; identify text-bearing assets without writing to the game installation.
3. Compare the TC strings against EN/ID source dictionaries and produce counts for exact, normalized, missing, duplicate, and ambiguous matches.
4. Decide whether the TC mapping quality is high enough for a small, isolated proof of concept using an approved, non-security-bypassing method.

The audit utility is `scripts/audit_translation_source.py`; its synthetic tests are in `tests/test_translation_audit.py`.

Until those checks pass, Patcher-AP remains a research tool, not a working translation patcher.

## 7. Local audit result — 2026-11-30

The user audited local Ruza-Lang commit `3f4a225636547fdb1dcd87df292ba8711cbf80ab`.

| Dictionary | Actual entries | File size |
|---|---:|---:|
| VStringPool EN | 76,181 | 6,922,806 bytes |
| VStringPool ID | 76,181 | 7,420,790 bytes |
| Static UI EN | 3,135 | 136,786 bytes |
| Static UI ID | 3,135 | 144,993 bytes |

All four source files parsed, and the root MIT license was detected. EN/ID key coverage is exact in both families: no missing IDs and no extra IDs. Static UI has zero placeholder/tag/pipe signature mismatches. VStringPool has 67 signature mismatches among 76,181 shared IDs (~0.088%). These require review; they are not automatically errors because valid language-specific formatting can differ, but placeholder and rich-text integrity must be confirmed.

The initial report did not include the text for each mismatch. The audit tool was updated to include up to 20 examples and per-language token signatures. Pull the new version and rerun the audit before deciding whether to accept, repair, or exclude each case.

The 76,181 observed count is the current local JSON count; the upstream contributor guide's stated 76,180 baseline is a separate published reference count. Keep the measured file count and documented baseline distinct until the source maintainer's intended extra entry is understood.

## 8. Integration gate

The four dictionaries are structurally complete as EN/ID key maps, but **not ready for direct TC import**. Conditions still open:

- Review the 67 VStringPool signature mismatches.
- Discover TC resource text identifiers; the JP IDs/keys are not assumed to match TC.
- Confirm target TC build and resource version.
- Establish an approved, non-security-bypassing way to use the mapping.


## 9. Interpreting the 67 VStringPool signature differences

The user's first-20 mismatch examples show that several differences are caused by `<ruby=...>...</ruby>` markup being present in only one language, or by language-specific ruby attributes. These are **tag-signature differences**, not automatically broken runtime placeholders.

A direct EN-versus-ID comparison is not sufficient to judge whether those ruby tags are valid. Ruza-Lang's own Indonesian build QA compares translated strings with the Japanese source entry (`jp`), checking rich-text tags, braces, printf tokens, and pipe/gender separators against that source. This means EN and ID may legitimately differ from each other while each still preserves the source's required syntax.

The updated audit therefore reports each mismatch category separately (`tags`, `braces`, `printf`, `pipes`) and retains all mismatching key examples. It also reports possible encoding-corruption markers separately; those are heuristic review flags, not automatic proof of mojibake. For a definitive QA decision, compare each language string against the original Japanese source/context for the same key, not just against the other translation.

Examples in the submitted report also contain suspicious sequences such as `ΓÇª`, `∩╝`, and `Y┼ì`. Verify these against the original source and the raw UTF-8 file before editing. Do not automatically replace characters or normalize them based solely on the console rendering.

## 10. Updated diagnostic commands

After pulling the latest Patcher-AP commit:

```cmd
python scripts\audit_translation_source.py --source-root "..\ruza-lang-reference"
```

The new report contains all mismatching VStringPool keys, per-category mismatch counts, and sample keys with possible encoding markers. It remains read-only.
