"""
demo_from_excel.py
==================
Demo script: converts the Company ABC Excel file through the normalizer
and exhibit builder WITHOUT needing a real PDF or API key.

This lets you test the full output pipeline immediately.

Usage:
    python demo_from_excel.py --input data/Company_ABC_2018_Claims_and_Enrollment_Data.xlsx
"""

import argparse
from pathlib import Path

import pandas as pd
from src.exhibit_builder import build_exhibit_from_df
from src.normalizer import normalize_to_long_format

OFFSETS = {"HMO/POS": 2, "PPO": 7, "Medicaid": 12, "Medicare": 17}
PROVIDERS = ["Provider A", "Provider B", "Provider C"]


def excel_to_long(path: str) -> pd.DataFrame:
    """Read the wide-format Company ABC Excel and return long-format DataFrame."""
    raw = pd.read_excel(path, sheet_name="Exhibit 2 - Detail", header=None)
    records = []
    for _, row in raw.iloc[8:20].iterrows():
        month = pd.to_datetime(row.iloc[0])
        for lob, col in OFFSETS.items():
            members = row.iloc[col]
            for j, provider in enumerate(PROVIDERS):
                pmpm = row.iloc[col + 1 + j]
                records.append(
                    {
                        "month": month,
                        "lob": lob,
                        "provider": provider,
                        "members": members,
                        "pmpm": pmpm,
                        "data_type": "pmpm",
                    }
                )
    return normalize_to_long_format({"records": records})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default="output/demo_exhibit.xlsx")
    args = parser.parse_args()

    if (
        Path(args.output).suffix.lower() != ".xlsx"
        or Path(args.input).resolve() == Path(args.output).resolve()
    ):
        parser.error("Choose an .xlsx output separate from the input file")

    print(f"\n📊 Loading: {args.input}")
    df = excel_to_long(args.input)
    print(f"   ✓ {len(df)} records | {df['lob'].nunique()} LOBs | {df['provider'].nunique()} providers")

    print(f"\n📁 Building exhibit: {args.output}")
    build_exhibit_from_df(df, args.output, source_pdf=Path(args.input).name)
    print(f"   ✓ Saved → {args.output}")

    print("\nPreview (first 5 rows):")
    print(df.head().to_string(index=False))
    print()


if __name__ == "__main__":
    main()
