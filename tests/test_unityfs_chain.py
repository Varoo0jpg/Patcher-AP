"""Synthetic tests for sequential UnityFS/UnityCN chain scanning."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from scan_unityfs_chain import scan_chain  # noqa: E402
from test_unitycn import _build_synthetic_bundle  # noqa: E402


class UnityFsChainTests(unittest.TestCase):
    def test_scans_two_concatenated_bundles(self):
        one, _, _ = _build_synthetic_bundle()
        two, _, _ = _build_synthetic_bundle()
        result = scan_chain(one + two)

        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(result["bundle_count"], 2)
        self.assertEqual(result["bundles"][0]["base_offset"], 0)
        self.assertEqual(result["bundles"][0]["end_offset"], len(one))
        self.assertEqual(result["bundles"][1]["base_offset"], len(one))
        self.assertEqual(result["bundles"][1]["end_offset"], len(one) + len(two))
        self.assertTrue(all(b["block_data_bounds_valid"] for b in result["bundles"]))
        self.assertTrue(all(b["directory_ranges_valid"] for b in result["bundles"]))

    def test_scans_three_concatenated_bundles(self):
        bundles = [_build_synthetic_bundle()[0] for _ in range(3)]
        result = scan_chain(b"".join(bundles))

        self.assertEqual(result["status"], "COMPLETE")
        self.assertEqual(result["bundle_count"], 3)
        self.assertEqual(
            [b["base_offset"] for b in result["bundles"]],
            [0, len(bundles[0]), len(bundles[0]) + len(bundles[1])],
        )

    def test_reports_non_unityfs_trailing_region(self):
        bundle, _, _ = _build_synthetic_bundle()
        tail = b"NOT-UNITYFS-TRAILER"
        result = scan_chain(bundle + tail)

        self.assertEqual(result["status"], "COMPLETE_WITH_TRAILING_DATA")
        self.assertEqual(result["bundle_count"], 1)
        self.assertEqual(result["trailing_region"]["offset"], len(bundle))
        self.assertEqual(result["trailing_region"]["size_bytes"], len(tail))
        self.assertEqual(result["trailing_region"]["preview_hex"], tail[:32].hex())

    def test_signature_at_boundary_but_invalid_bundle_is_error(self):
        bundle, _, _ = _build_synthetic_bundle()
        result = scan_chain(bundle + b"UnityFS\x00")

        self.assertEqual(result["status"], "CHAIN_PARSE_ERROR")
        self.assertEqual(result["bundle_count"], 1)
        self.assertEqual(result["next_offset"], len(bundle))
        self.assertIn("UnityFS header truncated", result["error"])

    def test_respects_bundle_limit(self):
        bundles = [_build_synthetic_bundle()[0] for _ in range(3)]
        result = scan_chain(b"".join(bundles), max_bundles=2)

        self.assertEqual(result["status"], "LIMIT_REACHED")
        self.assertEqual(result["bundle_count"], 2)
        self.assertEqual(result["next_offset"], len(bundles[0]) + len(bundles[1]))

    def test_rejects_zero_bundle_limit(self):
        with self.assertRaises(ValueError):
            scan_chain(b"", max_bundles=0)


if __name__ == "__main__":
    unittest.main()
