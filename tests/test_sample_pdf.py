"""Run the actual bundled PDF through pdfplumber. No model or Excel input."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from src.pdf_extractor import extract_pdf_content
from tools.extract_sample import PDF, extract


class ReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout, cls.rows = extract(PDF)

    def test_reproducible_snapshot(self):
        self.assertEqual(self.layout, json.loads(Path(PDF).with_name("extracted.json").read_text()))
        self.assertEqual([p["page"] for p in self.layout["pages"]], [1, 2, 3, 4])
        self.assertEqual(len(self.rows), 144)
        self.assertEqual(sum(round(r["paid_claims"] * 100) for r in self.rows), 2965890652)
        exposure = {(r["month"], r["lob"]): r["members"] for r in self.rows}
        self.assertEqual(len(exposure), 48)
        self.assertEqual(sum(exposure.values()), 1171448)
        self.assertEqual(sum(r["paid_claims"] == 0 for r in self.rows), 9)

    def test_cell_provenance(self):
        row = next(
            r
            for r in self.rows
            if r["lob"] == "PPO" and r["month"] == "2018-12-01" and r["provider"] == "Provider B"
        )
        self.assertEqual(
            (row["source_page"], row["source_row"], row["paid_claims"]), (2, 12, 26627.68)
        )

    def test_incomplete_page_or_mismatched_payment_stops_extraction(self):
        content = extract_pdf_content(str(PDF))
        table = content["pages"][1]["tables"][0]
        with patch("tools.extract_sample.extract_pdf_content", return_value=content):
            table[-1][4] = "266,276.80"
            with self.assertRaisesRegex(ValueError, "Rate mismatch"):
                extract(PDF)
            table.pop()
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                extract(PDF)
