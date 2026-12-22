"""Extract the published fixed-layout PDF with pdfplumber, independently of Excel."""

import json
import re
from calendar import month_abbr
from decimal import Decimal
from pathlib import Path

from src.llm_parser import validate_extracted_data
from src.normalizer import normalize_to_long_format
from src.pdf_extractor import classify_pages, extract_pdf_content

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "docs/company-abc.pdf"
PLANS = ["HMO/POS", "PPO", "Medicaid", "Medicare"]
FIELDS = ["Month", "Members", "A paid", "A PMPM", "B paid", "B PMPM", "C paid", "C PMPM"]


def extract(path=PDF):
    raw = extract_pdf_content(str(path))
    types = classify_pages(raw)
    if raw["total_pages"] != len(PLANS):
        raise ValueError("Expected four pages")
    pages, records = [], []
    for plan, page in zip(PLANS, raw["pages"], strict=True):
        number = page["page_number"]
        if types[number] != "summary_table" or plan not in page["text"].split():
            raise ValueError(f"Check page {number} and plan heading")
        if len(page["tables"]) != 1:
            raise ValueError("Expected one ruled table per page")
        header, *rows = page["tables"][0]
        if header != FIELDS or len(rows) != 12:
            raise ValueError("Incomplete table or invalid headings")
        pages.append({"plan": plan, "page": number, "rows": rows})
        for month, row in enumerate(rows, 1):
            if len(row) != 8 or row[0] != f"{month_abbr[month]} 2018":
                raise ValueError("Unexpected row order")
            if not re.fullmatch(r"[\d,]+", row[1]):
                raise ValueError("Invalid enrollment")
            members = int(row[1].replace(",", ""))
            if not members:
                raise ValueError("Missing exposure")
            for j, provider in enumerate("ABC"):
                paid = Decimal(row[2 + 2 * j].replace(",", ""))
                rate = Decimal(row[3 + 2 * j])
                if abs(paid / members - rate) > Decimal("0.00005"):
                    raise ValueError(f"Rate mismatch on page {number}, row {month}")
                records.append(
                    {
                        "month": f"2018-{month:02d}-01",
                        "lob": plan,
                        "provider": f"Provider {provider}",
                        "members": members,
                        "paid_claims": float(paid),
                        "pmpm": float(rate),
                        "data_type": "pmpm",
                        "source_page": number,
                        "source_row": month,
                    }
                )
    validation = validate_extracted_data({"records": records})
    if validation["errors"] or validation["warnings"]:
        raise ValueError(validation)
    df = normalize_to_long_format({"records": records})
    if df.duplicated(["month", "lob", "provider"]).any():
        raise ValueError("Repeated observation")
    return {"columns": FIELDS, "pages": pages}, records


if __name__ == "__main__":
    layout, records = extract()
    (ROOT / "docs/extracted.json").write_text(json.dumps(layout, indent=2) + "\n", encoding="utf-8")
    print(f"Validated {len(records)} observations from {len(layout['pages'])} PDF pages")
