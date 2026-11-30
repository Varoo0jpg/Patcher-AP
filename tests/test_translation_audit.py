"""Tests for the read-only translation source audit."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from audit_translation_source import audit_source  # noqa: E402


class TranslationSourceAuditTests(unittest.TestCase):
    def _make_source(self, root: Path) -> None:
        (root / "patches").mkdir(parents=True)
        (root / "LICENSE").write_text("MIT License\nCopyright (c) Example\n", encoding="utf-8")
        files = {
            "full-en-3219598.json": {
                "_comment": "English",
                "1": "Hello {0}",
                "2": "<b>Welcome</b>",
            },
            "full-id-3219598.json": {
                "_comment": "Indonesian",
                "1": "Halo {0}",
                "2": "<b>Selamat datang</b>",
            },
            "static-ui-en-3219598.json": {
                "_comment": "English UI",
                "A": "Confirm",
                "B": "Cancel",
            },
            "static-ui-id-3219598.json": {
                "_comment": "Indonesian UI",
                "A": "Konfirmasi",
                "C": "Kembali",
            },
        }
        for filename, data in files.items():
            (root / "patches" / filename).write_text(
                json.dumps(data, ensure_ascii=False), encoding="utf-8"
            )

    def test_reports_key_coverage_and_matching_tokens(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._make_source(root)
            report = audit_source(root)

        self.assertEqual(report["status"], "AUDIT_COMPLETE_WITH_WARNINGS")
        self.assertTrue(report["license"]["mit_detected"])
        self.assertEqual(report["files"]["vstring_en"]["entry_count"], 2)
        self.assertEqual(report["comparisons"]["vstring"]["shared_keys"], 2)
        self.assertEqual(report["comparisons"]["vstring"]["token_signature_mismatches"], 0)
        self.assertEqual(report["comparisons"]["static_ui"]["missing_from_indonesian"], 1)
        self.assertEqual(report["comparisons"]["static_ui"]["extra_in_indonesian"], 1)

    def test_reports_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._make_source(root)
            path = root / "patches" / "full-en-3219598.json"
            path.write_text('{"1":"one","1":"duplicate"}', encoding="utf-8")
            report = audit_source(root)

        self.assertEqual(report["files"]["vstring_en"]["duplicate_json_keys"], ["1"])
        self.assertIn("duplicate JSON keys", " ".join(report["warnings"]))


    def test_token_mismatch_report_contains_examples(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._make_source(root)
            en_path = root / "patches" / "full-en-3219598.json"
            id_path = root / "patches" / "full-id-3219598.json"
            en = json.loads(en_path.read_text(encoding="utf-8"))
            ident = json.loads(id_path.read_text(encoding="utf-8"))
            en["3"] = "Hello {0}"
            ident["3"] = "Halo {1}"
            en_path.write_text(json.dumps(en), encoding="utf-8")
            id_path.write_text(json.dumps(ident), encoding="utf-8")
            report = audit_source(root)

        comparison = report["comparisons"]["vstring"]
        self.assertEqual(comparison["token_signature_mismatches"], 1)
        self.assertEqual(comparison["token_mismatch_details"][0]["key"], "3")
        self.assertEqual(comparison["token_mismatch_details"][0]["english"], "Hello {0}")
        self.assertEqual(comparison["token_mismatch_details"][0]["indonesian"], "Halo {1}")
        self.assertEqual(comparison["token_mismatch_details"][0]["different_components"], ["braces"])
        self.assertEqual(comparison["token_mismatch_category_counts"]["braces"], 1)
        self.assertEqual(comparison["token_mismatch_category_counts"]["tags"], 0)


    def test_detects_suspect_encoding_markers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._make_source(root)
            id_path = root / "patches" / "full-id-3219598.json"
            ident = json.loads(id_path.read_text(encoding="utf-8"))
            ident["3"] = "Teks mencurigakan ΓÇª dan ∩╝"
            id_path.write_text(json.dumps(ident, ensure_ascii=False), encoding="utf-8")
            report = audit_source(root)

        details = report["files"]["vstring_id"]
        self.assertEqual(details["suspect_encoding_value_count"], 1)
        self.assertIn("3", details["suspect_encoding_sample_keys"])

    def test_missing_source_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self._make_source(root)
            (root / "patches" / "static-ui-id-3219598.json").unlink()
            report = audit_source(root)

        self.assertEqual(report["status"], "ERROR")
        self.assertTrue(any("Missing required dictionary" in e for e in report["errors"]))


if __name__ == "__main__":
    unittest.main()
