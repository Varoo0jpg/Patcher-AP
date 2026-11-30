# Reference Implementation Adaptation — JP to TC

**Target:** Azur Promilia Windows PC, Taiwan / Traditional Chinese client
**Language scope:** English (`en`) and Bahasa Indonesia (`id`) only
**Reference baseline audited:** `notnedar/ruza-lang` commit `3f4a225636547fdb1dcd87df292ba8711cbf80ab`; Lani27 repository metadata and contributor workflow inspected on 2026-11-30.

## Decision

Patcher-AP should reuse mature, generic engineering from Ruza-Lang and replace only its JP-specific discovery and compatibility assumptions with TC observations. Do not port the entire JP patch engine as a single unit and do not copy JP resource identifiers, offsets, hashes, package revisions, or expected build metadata into the TC project.

## Component-by-component adaptation

| Area | Existing reference implementation | Patcher-AP decision |
|---|---|---|
| UnityCN / UnityFS parsing | `src/crypto_lz4.rs`, `tools/unitycn-lib.mjs` | Reuse the read-only parser foundation already ported into `src/formats/unitycn.py`; harden it against real TC structures before any writer is considered. Preserve MIT attribution. |
| Sequential bundle discovery | `find_static_ui_subbundle_in_bytes` in `src/patch_engine.rs` scans candidate UnityFS signatures inside a `.r` container | Adapt as exact-boundary chain scanning. `scripts/scan_unityfs_chain.py` now follows each parsed bundle's declared end and stops at the first non-UnityFS boundary or parse error. It does not search arbitrary offsets. |
| VStringPool discovery | `probe_vstring_file` / `discover_pc_vstring` in `src/patch_engine.rs` | Reuse the structural validation pattern (deobfuscate a short header, validate offsets/count/section lengths, identify by structure). TC's `raw_base_package` format and its key/map applicability are not established yet; never assume JP's candidate thresholds or metadata are TC facts. |
| Static UI discovery | `discover_pc_static_ui` locates a Unity bundle and matches `STATIC_UI_CAB_NAME`, with an asset-name fallback | Reuse the two-stage method: fast candidate identification followed by validation inside the serialized asset. The JP CAB hash `CAB-d373fa6fedc5b221683a433ac01d8eb0` is only a hint; discover the TC CAB identity from TC data. |
| VStringPool layout | `tools/vstring-patcher.mjs` parses a section beginning at byte 4120, uses a 4096-byte mmap key, numeric IDs, and JP-specific repack spans | Reuse the parser/validator design only after confirming the TC header and source key. Do not copy the hardcoded JP spans `1495181..1563711` or `1658279..count-1`; TC mapping and safe writable ranges must be independently established. |
| Static UI serialization | `tools/static-text-patcher.mjs` uses a fixed sub-bundle offset/size and fixed object offsets | Reuse the generic idea of parsing key/value pairs and rebuilding a serialized object while preserving unrelated bytes. Do not copy JP constants `SUB_OFFSET=420062`, `SUB_SIZE=83151`, `DATA_OFF=3392`, `MB_NAME_OFF=3420`, or `OBJ0_SIZE_OFF=3220`. |
| Exact-size compression | `tools/unitycn-lib.mjs` and `src/patch_engine.rs` contain LZ4 compression and exact-size/multi-block budget logic | Reuse only after TC bundle layout and block budgets are proven. Current Patcher-AP scope stays read-only. |
| Translation pack format | `patches/full-en-3219598.json`, `patches/full-id-3219598.json`, Static UI dictionaries, `patches/custom-pack-template.json` | Use the EN/ID dictionaries as audited source candidates. Keep original IDs in source manifests; create a separate TC mapping after actual TC identifiers are discovered. |
| QA / validation | `tools/validate-pack.mjs`, `tools/verify-resources.mjs`, `tools/build-id-payloads.mjs` | Port schema validation, placeholder checks, rich-text balance, duplicate/key checks, and resource round-trip verification. Add language-vs-source validation where the original source/context is available; EN-vs-ID tag equality alone is not a sufficient correctness test. |
| Backup / state / rollback | `_ruza_state.json`, SHA-256 original/patched hashes, backup preservation, rollback logic in `src/patch_engine.rs` | Reuse the state machine and safeguards conceptually. Adapt game detection, storage paths, TC build IDs, and hash allowlists. No automatic write or rollback is enabled until TC compatibility is proven. |
| GUI | Rust desktop app and embedded HTML UI | Defer GUI port until read-only TC discovery and a permitted proof of concept are complete. The UI should expose exactly EN and ID. |

## JP-only values that must not be transplanted

The following are explicitly reference-client values, not TC facts:

- Executable/data roots containing `AzurPromiliaJP_Data`.
- JP resource revisions such as `3219598`, `3273853`, and `3283940`.
- JP build GUID and client version constants.
- JP Static UI CAB name and known `.r` filenames.
- JP original/patched SHA-256 allowlists.
- JP VStringPool numeric ID ranges and fixed repack spans.
- JP Static UI sub-bundle byte offset, exact size, MonoBehaviour offsets, and object table assumptions.
- JP font bundle filenames, font CAB names, and font-specific patch layouts.

These values must be replaced by observed TC metadata or omitted. An unknown TC build must remain unsupported rather than falling back to JP assumptions.

## What has already been confirmed on the TC installation

- Windows PC installation root: `E:\AzurPromilia_TC`.
- Data root: `AzurPromilia_TC_game\AzurPromilia_Data`.
- Inventory: 19 `.r` files under `.res\raw_base_package\BundleFiles`, 534 under `.res\default_package\BundleFiles`, 9,265 under `StreamingAssets\.res\default_package`, and 3 under `StreamingAssets\.res\static_package`.
- The same JP-reference UnityCN key/signature hypothesis successfully parsed a TC file in `StreamingAssets\.res\default_package` at offset 0 and another bundle at exact offset `2,832,924`.
- The second bundle's declared end was `2,967,482`; its trailing region began with `UnityFS\0`, making a third bundle a candidate. This has not yet been tested.
- One block was read/decompressed from the first bundle only. The project has not identified the actual TC VStringPool or Static UI asset yet.

## Work sequence from here

1. Run the new one-command chain scanner against the known TC `.r` sample. It will parse every sequential UnityFS bundle using exact declared boundaries and print all directory entries.
2. Use the confirmed CAB/file identities and the reference discovery method to inspect candidate serialized assets. Do not infer text content from a CAB hash or filename alone.
3. Independently inspect the 19 `raw_base_package` files for the VStringPool structure. Validate the 4096-byte mmap map against the TC layout before applying any IDs.
4. Compare verified TC source identifiers/strings against the EN/ID source dictionaries. Report exact matches, normalized matches, missing keys, duplicates, and ambiguous mappings.
5. Only after the TC format and mapping are verified should a small, isolated, non-destructive proof of concept be designed. Do not bypass authentication, DRM, anti-cheat, or integrity controls.
6. Port backup/state/rollback and the two-language GUI after the feasibility gate.

## One-command next diagnostic

From CMD at the Patcher-AP root:

```cmd
scripts\scan-unityfs-chain.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\StreamingAssets\.res\default_package\006iwep27zienxygbz9ziw.r"
```

This scan is read-only. It writes a JSON report under `reports\` and prints bundle offsets, declared sizes, directory names, and range-validation status. It removes the need to manually calculate and probe each next offset.
## Updated TC findings and next diagnostic — 2026-11-30

The sequential UnityFS chain scanner parsed 41 bundles in the supplied StreamingAssets/.res/default_package/006iwep27zienxygbz9ziw.r sample. Every bundle reported valid block-data and directory ranges. Distribution: 23 one-block, 2 two-block, 6 three-block, 4 four-block, 5 nine-block, and 1 seventy-one-block bundles. This completes sequential bundle enumeration for that one file; it does not identify a text-bearing asset.

A read-only VStringPool candidate probe is now available. It reads the 4096-byte mmap key from the user's external Ruza-Lang checkout at resources/mmap_key_4096.bin, validates the reference header at byte 4120 and the VString section header, then samples up to 16 offset-table records per candidate. It records the Ruza 500,000-entry threshold as a heuristic but does not use it to reject TC files. It does not export strings or modify game data.

Run from CMD at the Patcher-AP root:

```cmd
scripts\probe-vstring-candidates.cmd "E:\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\raw_base_package\BundleFiles" "E:\AzurPromilia_TC\ruza-lang-reference"
```

A RUZA_LAYOUT_CANDIDATE is only a structural candidate. It does not prove the file is the active TC VStringPool, validate every table entry, or establish that JP identifiers and TC identifiers match.