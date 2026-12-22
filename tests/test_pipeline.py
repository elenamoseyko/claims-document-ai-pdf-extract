"""Offline regression tests for the workbook and PDF pipeline."""

import json
import os
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd
from demo_from_excel import excel_to_long
from openpyxl import load_workbook
from src.exhibit_builder import build_exhibit_from_df
from src.llm_parser import parse_tables_with_llm, validate_extracted_data
from src.normalizer import normalize_to_long_format
from src.pipeline import run_pipeline

SAMPLE = Path(__file__).resolve().parents[1] / "data/Company_ABC_2018_Claims_and_Enrollment_Data.xlsx"
ROW = {"month": "2025-01-01", "lob": "PPO", "provider": "Network", "members": 100}
CONTENT = {
    "full_text": "PPO records",
    "pages": [{"page_number": 1, "text": "PPO records", "tables": []}],
}


def reply(text, stop="end_turn"):
    return SimpleNamespace(
        stop_reason=stop,
        content=[
            SimpleNamespace(type="thinking"),
            SimpleNamespace(type="text", text=text),
        ],
    )


class PipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "demo.xlsx"

    def test_sample_matches_source_enrollment_and_zero_pmpm(self):
        df = excel_to_long(SAMPLE)
        self.assertEqual(len(df), 144)
        self.assertEqual(df.paid_claims.eq(0).sum(), 9)
        build_exhibit_from_df(df, str(self.output), source_pdf=SAMPLE.name)
        wb = load_workbook(self.output)
        self.assertAlmostEqual(wb["Cover"]["B9"].value, 1171448 / 12)
        self.assertEqual(wb.worksheets[2]["B7"].value, 47226)
        self.assertEqual(wb.worksheets[2]["E39"].value, 0)
        wb.close()

    def test_derive_both_directions_and_avoid_zero_denominator(self):
        df = normalize_to_long_format(
            {
                "records": [
                    dict(ROW, paid_claims="250"),
                    dict(ROW, provider="B", pmpm=0),
                    dict(ROW, provider="C", members=None, paid_claims=300),
                    dict(ROW, lob="Other", members=0, paid_claims=100),
                ]
            }
        ).set_index(["lob", "provider"])
        self.assertEqual(df.loc[("PPO", "Network"), "pmpm"], 2.5)
        self.assertEqual(df.loc[("PPO", "B"), "paid_claims"], 0)
        self.assertEqual(df.loc[("PPO", "C"), "pmpm"], 3)
        self.assertTrue(pd.isna(df.loc[("Other", "Network"), "pmpm"]))

    def test_missing_fields_and_zero_spending_stay_distinct(self):
        df = normalize_to_long_format(
            {
                "records": [
                    dict(ROW, pmpm=0),
                    dict(ROW, lob="HMO", members=300),
                    {"month": "2025-01-01", "paid_claims": 40},
                ]
            }
        )
        build_exhibit_from_df(df, str(self.output))
        wb = load_workbook(self.output)
        self.assertEqual(wb["Cover"]["B9"].value, "N/A")
        self.assertEqual(wb.worksheets[1]["B6"].value, 0)
        self.assertIsNone(wb.worksheets[1]["C6"].value)
        wb.close()

    def test_cross_check_includes_zero_and_rejects_ambiguous_enrollment(self):
        report = validate_extracted_data({"records": [dict(ROW, pmpm=0, paid_claims=40)]})
        self.assertTrue(report["warnings"])
        with self.assertRaisesRegex(ValueError, "Conflicting enrollment"):
            normalize_to_long_format({"records": [ROW, dict(ROW, provider="B", members=30)]})

    def test_itemized_payments_and_duplicate_monthly_totals(self):
        rows = [dict(ROW, paid_claims=amount, data_type="eob_line") for amount in (130, 70)]
        build_exhibit_from_df(normalize_to_long_format({"records": rows}), str(self.output))
        wb = load_workbook(self.output)
        self.assertEqual(wb.worksheets[1]["B6"].value, 2)
        self.assertEqual(wb["Cover"]["B9"].value, 100)
        wb.close()
        rows[0]["data_type"] = "paid_claims"
        with self.assertRaisesRegex(ValueError, "duplicate"):
            build_exhibit_from_df(normalize_to_long_format({"records": rows}), str(self.output))

    @patch("src.pipeline.extract_pdf_content", return_value=CONTENT)
    def test_pipeline_uses_one_configured_model_and_writes_three_files(self, extract):
        client = Mock()
        client.messages.create.side_effect = [
            reply('{"document_type": "pmpm_summary"}'),
            reply(json.dumps({"records": [dict(ROW, paid_claims=120)]})),
            reply("Reviewed summary"),
        ]
        with patch.dict(os.environ, {"ANTHROPIC_MODEL": "test-model"}), redirect_stdout(StringIO()):
            result = run_pipeline("sample.pdf", str(self.folder), client=client)
        calls = client.messages.create.call_args_list
        self.assertEqual([c.kwargs["model"] for c in calls], ["test-model"] * 3)
        self.assertEqual(result["df"].iloc[0]["pmpm"], 1.2)
        self.assertTrue(Path(result["excel_path"]).is_file())
        self.assertEqual(
            json.loads(Path(result["json_path"]).read_text())["document_type"], "pmpm_summary"
        )
        self.assertEqual((self.folder / "sample_report.md").read_text(), "Reviewed summary")

    @patch("src.pipeline.extract_pdf_content", return_value=CONTENT)
    def test_invalid_responses_do_not_create_reports(self, extract):
        for response in (
            reply("invalid"),
            reply("[]"),
            reply('{"records": []}'),
            reply('{"records": [{"month": "2025-02-30", "pmpm": 10}]}'),
            reply("{}", stop="max_tokens"),
        ):
            client = Mock()
            client.messages.create.side_effect = [reply("{}"), response]
            with self.assertRaises(ValueError), redirect_stdout(StringIO()):
                run_pipeline("bad.pdf", str(self.folder), client=client)
            self.assertEqual(list(self.folder.iterdir()), [])

    def test_empty_or_oversize_content_is_not_submitted(self):
        client = Mock()
        for content in ("", " " * 10, "A" * 48001):
            with self.assertRaises(ValueError):
                parse_tables_with_llm({"full_text": content}, client)
        client.messages.create.assert_not_called()
