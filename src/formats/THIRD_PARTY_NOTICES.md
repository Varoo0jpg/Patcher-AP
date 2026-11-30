# Third-party notices

## `unitycn.py`

The UnityFS/UnityCN container parsing logic in `unitycn.py` (header
layout, the nibble-substitution block cipher construction, and the
LZ4 block framing) was translated from Rust to Python based on the
implementation in:

- Project: `notnedar/ruza-lang` (<https://github.com/notnedar/ruza-lang>)
- File referenced: `src/crypto_lz4.rs`
- License: MIT

```
MIT License

Copyright (c) 2026 Ruza-Lang Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

Notes on scope:

- The underlying "UnityCN" bundle-encryption scheme itself is a
  publicly documented Unity asset-bundle format, independently
  re-implemented by multiple open-source tools (for example
  AssetStudio's UnityCN plugin). No proprietary Azur Promilia game
  asset, code, or key is embedded in this repository.
- The specific 16-byte key/signature constants carried over as a
  *hypothesis* for the TC client (`UNITYCN_KEY_HYPOTHESIS`,
  `UNITYCN_SIG_HYPOTHESIS` in `unitycn.py`) are a JP-client reference
  value, not a confirmed TC value. See `docs/RESEARCH_NOTES.md`.
- If this hypothesis is confirmed or replaced with a TC-specific value
  obtained independently and legitimately from the user's own local
  installation, that value should be documented the same way: as a
  hypothesis until independently reproduced, never asserted as fact
  from a single unverified source.

## probe_vstring_candidates.py

The read-only VStringPool candidate probe follows the mmap XOR transform and structural header-validation pattern from notnedar/ruza-lang:
- Files referenced: src/crypto_lz4.rs and src/patch_engine.rs
- License: MIT
- The 4096-byte resources/mmap_key_4096.bin is read from the user's separate Ruza-Lang checkout at runtime and is not copied into Patcher-AP.

The MIT notice above applies to this adapted reference implementation. The probe validates only sampled structural records and does not claim TC compatibility or modify resource files.