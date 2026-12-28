"""Regression tests. Run with: python -m unittest -v"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import extract
from dashboard import render_dashboard


class ExtractionTests(unittest.TestCase):
    def test_sample_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = extract.run(extract.BASE_DIR / "sample_data", Path(tmp))
            s = result["summary"]
            self.assertEqual((s["documents"], s["valid"], s["flagged"], s["duplicates"]), (10, 8, 1, 1))
            by_file = {r["source_file"][:2]: r for r in result["invoices"]}
            self.assertEqual({i["code"] for i in by_file["07"]["issues"]},
                             {"tax_mismatch", "total_mismatch"})
            self.assertEqual(by_file["10"]["status"], "duplicate")
            self.assertEqual(by_file["02"]["category"], "Marketing")
            self.assertEqual(by_file["04"]["category"], "Logistics")
            self.assertEqual(by_file["08"]["category"], "Equipment")
            for name in ("extracted_invoices.csv", "extracted_invoices.json", "invoice_dashboard.html"):
                self.assertGreater((Path(tmp) / name).stat().st_size, 0)

    def raw(self):
        path = next((extract.BASE_DIR / "sample_data").glob("01*"))
        return extract.DeterministicParser().extract(extract.document_to_text(path.read_text(), path.suffix))

    def test_arithmetic_and_missing_fields(self):
        raw = self.raw()
        raw["line_items"][0]["amount"] = "1.00"
        raw["date"] = "not a date"
        raw["vendor"] = None
        record = extract.normalize_and_validate(raw)
        codes = {i["code"] for i in record["issues"]}
        self.assertTrue({"line_amount_mismatch", "subtotal_mismatch", "invalid_date", "missing_field"} <= codes)

    def test_possible_duplicate(self):
        a = extract.normalize_and_validate(self.raw())
        raw = self.raw()
        raw["invoice_id"] = "OTHER-1"
        b = extract.normalize_and_validate(raw)
        a["source_file"], b["source_file"] = "a.txt", "b.txt"
        extract.mark_duplicates([a, b])
        self.assertEqual(b["status"], "flagged")
        self.assertEqual(b["issues"][0]["code"], "possible_duplicate")

    def test_llm_adapter_mocked(self):
        raw = self.raw()
        response = MagicMock()
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(raw)}}]}).encode()
        response.__enter__.return_value = response
        opener = MagicMock()
        opener.open.return_value = response
        with patch("extract.request.build_opener", return_value=opener):
            adapter = extract.OpenAICompatibleAdapter("test-key", "test-model")
            self.assertEqual(adapter.extract("invoice text"), raw)
        sent = opener.open.call_args.args[0]
        self.assertEqual(json.loads(sent.data)["model"], "test-model")

    def test_fallback_and_html_escaping(self):
        class Failing:
            name = "llm"
            def extract(self, text):
                raise RuntimeError("Simulated API failure")

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertLogs("invoice_extractor", level="WARNING"):
                result = extract.run(extract.BASE_DIR / "sample_data", Path(tmp), Failing(), fallback=True)
            self.assertEqual(result["summary"]["valid"], 0)
            self.assertTrue(all(r["extraction_method"] == "offline-fallback" for r in result["invoices"]))
            result["invoices"][0]["vendor"] = "<script>alert(1)</script>"
            rendered = render_dashboard(result)
            self.assertNotIn("<script>alert(1)</script>", rendered)
            self.assertIn("&lt;script&gt;", rendered)


if __name__ == "__main__":
    unittest.main()
