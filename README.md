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

1. **TC installation audit** — identify the game root, executable metadata, data directory, resource layout, and installed build without changing game files.
2. **Localization feasibility** — establish which text resources are accessible through documented or otherwise permitted formats, and determine whether the English catalog can be mapped to the TC client.
3. **Translation data** — define a versioned English catalog with stable IDs, context, placeholder checks, and terminology.
4. **Patcher architecture** — build a Windows application with detection, compatibility gates, backup, validation, dry-run, apply, and rollback.
5. **Testing and release** — test against copies or disposable test installations first; publish build support and limitations for every release.

## Repository layout

- `scripts/` — read-only diagnostics and developer utilities.
- `docs/` — research findings, architecture decisions, and test procedures.
- `translations/` — project-authored English localization data (to be added after the source format is verified).
- `src/` — patcher application (to be added after the compatibility investigation).

## First diagnostic

After cloning this repository, run the read-only inspection script from PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\inspect-tc-installation.ps1 -GameRoot "D:\Games\AzurPromilia_TC"
```

Replace the example path with the folder that contains your TC game installation. The script writes a report under `reports\` and does not alter game files. Review the report before sharing it; remove personal directory names if necessary.

## Research references

See [TC and JP compatibility notes](docs/RESEARCH_NOTES.md) for the initial repository audit and the evidence behind the project scope.

## Disclaimer

Patcher-AP is an independent community project and is not affiliated with or endorsed by the game publisher or regional operators. Compatibility, service terms, and account risks must be reviewed before using any third-party modification. This repository currently provides research and read-only diagnostics only.
