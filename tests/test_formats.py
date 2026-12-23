"""Check the shipped digital PDFs and image-only samples offline."""

import hashlib
import json
import unittest
from pathlib import Path

import pdfplumber

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Formats(unittest.TestCase):
    def test_pdf_fingerprints_and_scans(self):
        snapshot = json.loads((DOCS / "quality.json").read_text())
        for row in snapshot["samples"]:
            pdf = DOCS / row["file"]
            self.assertEqual(hashlib.sha256(pdf.read_bytes()).hexdigest(), row["sha256"])
            with pdfplumber.open(pdf) as file:
                page = file.pages[row["page"] - 1]
                if row["confidence"] is not None:
                    self.assertFalse(page.chars)
                    self.assertEqual(len(page.images), 1)
                else:
                    self.assertTrue(page.chars)

    def test_readers_and_workbook(self):
        try:
            from tools.check_formats import gold, read_grid, read_ledger, read_matrix
        except ImportError as exc:
            self.skipTest("Install requirements-demo.txt for format tests: " + str(exc))
        expected = gold()
        self.assertEqual(read_grid(DOCS / "company-abc.pdf"), expected)
        self.assertEqual(read_ledger(DOCS / "ledger.pdf"), expected)
        self.assertEqual(read_matrix(DOCS / "matrix.pdf"), expected)
        self.assertEqual(json.loads((DOCS / "quality.json").read_text())["truth"], expected)
