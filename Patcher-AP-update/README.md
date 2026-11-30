# Patcher-AP

A Windows PC localization project for **Azur Promilia — Taiwan / Traditional Chinese (TC) client**.

> **Project status: Research / compatibility discovery.**
> This repository does not yet contain a working game patch. No game files should be modified until the installed TC build and a supported localization method have been verified.

## Objective

Develop an English-language experience for an existing TC installation without requiring the user to reinstall the JP client or migrate launchers. The project will first identify the TC client's file layout and localization boundaries, then select a maintainable implementation.

## Target definition

In this project, **TC** means the Taiwan-region PC client using Traditional Chinese text. It does not mean the Japan (JP) client or the Mainland China (CN) client.

The project is intended for Windows PC. Mobile clients are out of scope unless explicitly added later.

## Engineering principles

- Detect the target client and its build before doing anything.
- Treat unknown builds and unknown file states as **unsupported**; fail closed.
- Keep translation data separate from patcher code.
- Back up every file before any supported change and verify restoration.
- Use atomic writes, SHA-256 validation, clear logs, and a dry-run mode.
- Never overwrite user changes or an unknown third-party modification.
- Do not distribute original game assets, proprietary keys, or files that the project does not have permission to redistribute.
- Do not inject into the game process, modify memory, disable or bypass anti-cheat, authentication, DRM, or other game security controls, or disguise modified files to defeat integrity checks.

If the only available way to change a protected game resource requires bypassing a security or integrity mechanism, this project will use a non-invasive translation overlay or another supported route instead.

## Planned milestones

1. **TC installation audit** — identify the game root, executable metadata, data directory, resource layout, and installed build without changing game files. *(Diagnostic ready; awaiting a run against a real TC install.)*
2. **Localization feasibility** — establish which text resources are accessible through documented or otherwise permitted formats, and determine whether the English catalog can be mapped to the TC client. *(In progress: a read-only UnityFS/UnityCN bundle parser and probe tool now exist; the key UnityCN decryption key/signature hypothesis still needs confirmation against a real TC `.r` file — see `docs/RESEARCH_NOTES.md`.)*
3. **Translation data** — define a versioned English catalog with stable IDs, context, placeholder checks, and terminology. *(Not started; depends on milestone 2.)*
4. **Patcher architecture** — build a Windows application with detection, compatibility gates, backup, validation, dry-run, apply, and rollback. *(Not started; depends on milestones 2–3.)*
5. **Testing and release** — test against copies or disposable test installations first; publish build support and limitations for every release.

## Repository layout

- `scripts/` — read-only diagnostics and developer utilities.
  - `inspect-tc-installation.cmd` / `inspect_tc_installation.py` — installation audit (milestone 1).
  - `probe-unitycn-bundle.cmd` / `probe_unitycn_bundle.py` — UnityCN bundle feasibility probe (milestone 2).
- `src/formats/` — read-only parsers for game asset container formats (currently: `unitycn.py`, a UnityFS/UnityCN bundle reader; see `THIRD_PARTY_NOTICES.md` for attribution).
- `tests/` — unit tests that run entirely against synthetic data; no real game file is required or used.
- `docs/` — research findings, architecture decisions, and test procedures.
- `translations/` — project-authored English localization data (to be added after the source format is verified).

## First diagnostic (installation audit)

After cloning this repository, run the read-only inspection script from Command Prompt (CMD):

```cmd
scripts\inspect-tc-installation.cmd "D:\Games\AzurPromilia_TC"
```

Replace the example path with the folder that contains your TC game installation (either the folder that directly contains `AzurPromilia_TC_game`, or that folder itself). The script writes a report under `reports\` and does not alter game files. Review the report before sharing it; remove personal directory names if necessary.

A Python equivalent (`scripts/inspect_tc_installation.py`) is also available if you prefer:

```bash
python scripts/inspect_tc_installation.py --game-root "D:\Games\AzurPromilia_TC"
```

## Second diagnostic (bundle feasibility probe)

Once you have a game root from the first diagnostic, point the probe at **one** `.r` bundle file found under a reported resource folder (for example `.res\default_package\BundleFiles\<something>.r`):

```cmd
scripts\probe-unitycn-bundle.cmd "D:\Games\AzurPromilia_TC\AzurPromilia_TC_game\AzurPromilia_Data\.res\default_package\BundleFiles\<something>.r"
```

This is read-only: it never writes to the file you point it at. It writes a JSON report under `reports\` and prints a summary. See `docs/RESEARCH_NOTES.md` for what the result does and does not prove.

Running the Python test suite (no game file needed):

```bash
python -m unittest discover -s tests -v
```

## Research references

See [TC and JP compatibility notes](docs/RESEARCH_NOTES.md) for the initial repository audit and the evidence behind the project scope.

## Disclaimer

Patcher-AP is an independent community project and is not affiliated with or endorsed by the game publisher or regional operators. Compatibility, service terms, and account risks must be reviewed before using any third-party modification. This repository currently provides research and read-only diagnostics only.
