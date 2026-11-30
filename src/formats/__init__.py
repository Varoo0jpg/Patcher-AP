"""Read-only game-asset container format parsers used by Patcher-AP.

Every module in this package is read-only by design: it may parse and
decode bytes already present on disk, but it must never write, patch,
re-encrypt, or otherwise modify a game file. Localization *writing*
belongs in a separate, explicitly reviewed module once a supported
round-trip (decode -> re-encode -> verify) has been established for a
real TC build.
"""
