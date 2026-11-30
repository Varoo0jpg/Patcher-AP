# Research Notes — Initial Repository Audit

**Audit date:** 2026-11-30  
**Target:** Windows PC, Taiwan / Traditional Chinese (TC) client  
**Status:** Preliminary; local installation not yet inspected

## Executive findings

The two original references are useful for understanding the JP localization ecosystem, but neither can be treated as a drop-in TC patcher. A third public repository surfaced during the audit and contains TC-specific research. It is a valuable compatibility reference, but its published source tree is not a complete, independently reproducible asset-building pipeline.

The first implementation step is therefore a **read-only audit of the user's installed TC client**. We should not guess executable names, package identifiers, file hashes, or resource revisions from a JP build.

## Repository findings

### 1. Patcher-AP — this project

- Repository: https://github.com/Varoo0jpg/Patcher-AP
- Default branch: `main`
- Initial state at audit: only a minimal README; no patcher implementation or release assets.
- Write access is available to the connected GitHub account.

### 2. Lani27/azur-promilia-english-patch

- Repository: https://github.com/Lani27/azur-promilia-english-patch
- Its README explicitly identifies the target as the **Japanese PC client** and asks users to select the directory containing `AzurPromiliaJP.exe`.
- Its current public channel metadata identifies JP-side game content packages, including package revision `3273853` and launcher version `1.0.1` (metadata read on 2026-11-30).
- The repository has an extensive English catalog and translation workflow. These are useful references for terminology, context, placeholders, and contributor review.
- **Compatibility conclusion:** do not point its patcher at a TC installation. Its executable, target paths, content metadata, and verified source identities are JP-specific.
- The repository's license is marked `Other`; do not copy implementation code or redistribute its translation data without confirming the applicable permissions.

### 3. notnedar/ruza-lang

- Repository: https://github.com/notnedar/ruza-lang
- Language and UI implementation: Rust with a Tao/Wry desktop shell.
- It documents useful engineering patterns such as build detection, SHA-256 backup/restore, translation-pack validation, placeholder checks, and explicit rollback.
- Its published patch engine still declares JP-specific paths such as `AzurPromiliaJP_Data`, a JP Android package identifier, JP-side source hashes, and JP package metadata.
- **Compatibility conclusion:** its architecture can inform our design, but its current target constants and patch payloads do not establish TC support.
- The repository declares the MIT License. Any future code reuse would still require preserving the applicable copyright and license notices and reviewing the exact files being reused.

### 4. KironYao/Azur-Promilia-TC-Translation — additional TC reference

- Repository: https://github.com/KironYao/Azur-Promilia-TC-Translation
- Its README describes a JP-to-TC Traditional Chinese patch and a separate optional TC-side visual modification. It is not an English patcher.
- It documents a TC installation layout containing `AzurPromilia_TC_game` and an `AzurPromilia_Data` data directory.
- Its README reports TC resource revision `3273850` for its 2026-11-27 release baseline. This is a historical reference value, **not proof of the user's currently installed build**.
- The published target-discovery source contains TC-specific resource locations and font identifiers. This is useful evidence for what to inspect locally.
- The README states that critical resource-decryption keys and some lower-level modules are not included in the public repository. Therefore, cloning the public tree alone does not reproduce its complete asset-building workflow.
- It also warns that client modification may conflict with game terms or trigger account restrictions; it says anti-cheat compatibility was not tested.
- **Compatibility conclusion:** this is the closest public TC-specific reference found so far, but it does not provide an English translation pipeline that we can simply reuse.

## Current external game-status context

The regional launch information reviewed on 2026-11-30 indicates that the Taiwan service is a separate regional client from the JP and Mainland China clients. The Taiwan client is described as using Traditional Chinese text. The official PlayPark SEA announcement lists English among the planned SEA language options, but it is a separate service and must not be confused with the installed Taiwan client.

References:
- Taiwan PC/client download information: https://azurpromilia.jimi-global.com/
- Official SEA announcement and its planned language list: https://azurpromilia.playpark.com/en/news/sea-official-announcement/
- JP community patch README: https://github.com/Lani27/azur-promilia-english-patch
- TC compatibility reference: https://github.com/KironYao/Azur-Promilia-TC-Translation

## Technical decisions

1. **TC-first detection.** The patcher must identify the Taiwan client explicitly and reject JP/CN/unknown clients.
2. **Build-specific support.** A patch is valid only for an inspected and tested TC build. Never infer support from a JP package revision.
3. **Read-only first.** The initial diagnostic reports directory layout and executable metadata only. It does not change, decrypt, repack, or replace game resources.
4. **Permission boundary.** Do not implement integrity spoofing, manifest/checksum deception, security-control bypass, process injection, or memory modification. If a protected asset requires such a bypass, choose an overlay or another permitted mechanism.
5. **Data rights.** Keep original game assets and proprietary keys out of this repository. Translation entries must be project-authored or used with permission.

## Next required evidence

Run `scripts/inspect-tc-installation.cmd` from Command Prompt (CMD) against the user's actual TC installation and review the generated report. The first-pass script is pure CMD and does not invoke PowerShell. We need to confirm:

- the actual selected game root and the presence of `AzurPromilia_TC_game`;
- the actual data-directory name;
- executable names and embedded file-version metadata;
- whether the documented resource folders exist in this particular install;
- the locally installed build/resource revision, if it can be identified through an ordinary readable metadata file.

Only after that audit should we decide whether a supported localization mechanism exists for this client.

## Technical deep dive — UnityFS/UnityCN bundle format (2026-11-30)

The `.r` files referenced by `inspect_tc_installation.py`'s resource-folder
scan (`.res/raw_base_package/BundleFiles`, etc.) are consistent with Unity
`UnityFS` asset bundles. `notnedar/ruza-lang`'s JP-targeted implementation
documents that its JP bundles additionally use **"UnityCN"**, a publicly
known Unity asset-bundle block-encryption scheme (also independently
implemented by other open-source tools such as AssetStudio's UnityCN
plugin). It layers a 16-byte-derived nibble-substitution cipher over the
structural bytes of each LZ4-compressed block.

**What we ported.** `src/formats/unitycn.py` is a pure-Python-stdlib,
read-only translation of that parsing logic (header layout, cipher
construction, LZ4 block framing), together with a from-scratch
pure-Python AES-128 single-block implementation (needed because the
cipher uses AES only as a small keyed PRF, not for bulk encryption).
Both are covered by an 11-case unit test suite (`tests/test_unitycn.py`)
built entirely from synthetic, self-generated data — no real game file
was needed or used to write or verify this port. Full attribution is in
`src/formats/THIRD_PARTY_NOTICES.md` (ruza-lang is MIT-licensed).

**The open question: does the JP key/signature apply to TC?** `ruza-lang`
hardcodes one JP-specific 16-byte key (`z4l23bh5#35h&321`) and one
16-byte signature (`#$manjuuunity*!@`). Nothing published so far proves
these are shared across the JP and TC clients. They may be:

- identical, if the key is baked into a shared engine/SDK layer common
  to every regional client of the same publisher, or
- different per region, if each regional build is issued its own key
  (this is the more conservative assumption, and is why
  `src/formats/unitycn.py` calls these values a *hypothesis* and takes
  the key/signature as parameters rather than hardcoding them).

`src/formats/unitycn.py` fails closed: if the supplied key/signature
pair does not unlock a given bundle's header, `UnityCnBundle.parse`
raises instead of guessing or silently falling back. This matches
decision #2 in this document ("Build-specific support").

**New read-only diagnostic.** `scripts/probe_unitycn_bundle.py`
(CMD wrapper: `scripts/probe-unitycn-bundle.cmd`) takes exactly one
`.r` file from the user's real TC installation and reports, without
writing to that file:

- whether the JP-reference key/signature hypothesis unlocks its header;
- the embedded Unity player/engine version strings, if it does;
- the bundle's internal directory (asset file names and sizes only);
- optionally, a short (default 256-byte) hex preview of one decoded
  block plus a rough text-likeness heuristic, as a feasibility signal
  only — this is not a text-extraction or translation tool.

**Required next step.** We cannot resolve the open question above
from this sandboxed research environment — it requires a real file
from the user's local TC installation, which is not available here.
The user should:

1. Run `scripts\inspect-tc-installation.cmd` first (if not already
   done) and locate one concrete `.r` file under one of the reported
   resource folders.
2. Run `scripts\probe-unitycn-bundle.cmd "<path to that .r file>"`.
3. Share the resulting `reports\unitycn-probe-*.json` (after checking
   it for personal path names) so this document can be updated with a
   confirmed, evidence-backed answer instead of a hypothesis.

If the hypothesis fails, the next step is **not** to guess further
keys. A TC-specific key would need to come from the user's own,
independently legitimate analysis of their own local installation
(for example, publicly documented static analysis of the client's own
code, the same category of technique the `KironYao` reference reports
relying on for its own key material) — never from asking for or
reproducing another party's undisclosed proprietary material.
