"""Convert claims PDFs to validated JSON, Excel and Markdown with python -m src.pipeline."""

import argparse
import json
import os
from pathlib import Path
from typing import Any

import pandas as pd

from .exhibit_builder import build_exhibit_from_df
from .llm_parser import (
    DEFAULT_MODEL,
    parse_tables_with_llm,
    response_text,
    validate_extracted_data,
)
from .normalizer import enrollment_by_lob, normalize_to_long_format
from .pdf_extractor import classify_pages, extract_pdf_content


def run_pipeline(
    pdf_path: str, output_dir: str = "output", *, client=None, model: str | None = None
) -> dict[str, Any]:
    """
    Full PDF → Exhibit pipeline.
    Returns a dict with keys: df, excel_path, json_path, narrative
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(output_dir)
    model = model or os.getenv("ANTHROPIC_MODEL") or DEFAULT_MODEL
    stem = pdf_path.stem

    print(f"\n📄 Processing: {pdf_path.name}")

    # ── Step 1: Extract text + tables from PDF ─────────────────────────────
    print("  [1/5] Extracting PDF content...")
    raw_content = extract_pdf_content(str(pdf_path))
    page_types = classify_pages(raw_content)
    print(f"        {len(raw_content['pages'])} pages | types: {', '.join(set(page_types.values()))}")

    # ── Step 2: LLM structured extraction ─────────────────────────────────
    print("  [2/5] Parsing tables with LLM...")
    if not raw_content["full_text"].strip():
        raise ValueError("No readable text in PDF. Apply OCR before running the pipeline.")
    if client is None:
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise ValueError("Set ANTHROPIC_API_KEY or use demo_from_excel.py for the offline demo")
        from anthropic import Anthropic

        client = Anthropic()
    extracted = parse_tables_with_llm(raw_content, client, model=model)

    # ── Step 3: Validate ───────────────────────────────────────────────────
    print("  [3/5] Validating extracted data...")
    validation = validate_extracted_data(extracted)
    if validation["warnings"]:
        for w in validation["warnings"]:
            print(f"        ⚠️  {w}")
    if validation["errors"]:
        raise ValueError(" | ".join(validation["errors"]))

    # ── Step 4: Normalise → DataFrame ──────────────────────────────────────
    print("  [4/5] Normalising to long format...")
    df = normalize_to_long_format(extracted)
    print(f"        DataFrame: {df.shape[0]} rows × {df.shape[1]} columns")

    # ── Step 5: Export ─────────────────────────────────────────────────────
    print("  [5/5] Exporting exhibits...")
    excel_path = out_dir / f"{stem}_exhibit.xlsx"
    json_path = out_dir / f"{stem}_data.json"

    narrative = _generate_narrative(df, extracted, client, model)
    out_dir.mkdir(parents=True, exist_ok=True)
    build_exhibit_from_df(df, str(excel_path), source_pdf=pdf_path.name)
    json_path.write_text(json.dumps(extracted, indent=2, default=str), encoding="utf-8")

    narrative_path = out_dir / f"{stem}_report.md"
    narrative_path.write_text(narrative, encoding="utf-8")

    print(f"\n  ✅ Excel exhibit → {excel_path}")
    print(f"  ✅ JSON data     → {json_path}")
    print(f"  ✅ Report        → {narrative_path}\n")

    return {
        "df": df,
        "excel_path": str(excel_path),
        "json_path": str(json_path),
        "narrative": narrative,
        "validation": validation,
    }


def run_batch(folder: str, output_dir: str = "output") -> list[dict]:
    """Process all PDFs in a folder."""
    pdfs = list(Path(folder).glob("*.pdf"))
    if not pdfs:
        print(f"No PDF files found in {folder}")
        return []

    print(f"\n📂 Batch processing {len(pdfs)} PDFs from {folder}")
    results = []
    for pdf in pdfs:
        try:
            result = run_pipeline(str(pdf), output_dir)
            results.append({"file": pdf.name, "status": "success", **result})
        except Exception as e:
            print(f"  ❌ Failed: {pdf.name} — {e}")
            results.append({"file": pdf.name, "status": "error", "error": str(e)})

    success = sum(1 for r in results if r["status"] == "success")
    print(f"\n📊 Batch complete: {success}/{len(pdfs)} succeeded")
    return results


def _generate_narrative(df: pd.DataFrame, extracted: dict, client, model: str) -> str:
    """Use Claude to write a narrative summary of the extracted claims data."""
    if df.empty:
        return "No data extracted from the PDF."

    counts = enrollment_by_lob(df)
    monthly = counts.groupby(level="month").sum(min_count=1)
    enrollment = monthly.to_string() if counts.notna().all() else "Incomplete enrollment"
    data_summary = df[["pmpm", "paid_claims"]].describe().to_string()
    records_preview = df.head(6).to_json(orient="records", date_format="iso")

    prompt = f"""You are an actuarial analyst. Based on the following extracted claims data,
write a concise professional narrative (3-5 paragraphs) suitable for a client report.

Monthly enrollment (already counted once per line of business):
{enrollment}

Record-level statistics (unweighted, do not treat as portfolio averages):
{data_summary}

Sample records (first 6):
{records_preview}

Extraction metadata:
- Source type: {extracted.get("document_type", "unknown")}
- Periods detected: {extracted.get("periods", "unknown")}
- LOBs detected: {extracted.get("lines_of_business", "unknown")}
- Providers detected: {extracted.get("providers", "unknown")}

Write a professional narrative with sections: Executive Summary, Key Findings, Notable Observations.
Use specific numbers where available. Be concise and client-ready."""

    response = client.messages.create(
        model=model,
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}],
    )
    return response_text(response)


# ── CLI ────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PDF Claims Report → Excel Exhibit")
    parser.add_argument("--input", required=True, help="PDF file or folder (with --batch)")
    parser.add_argument("--output", default="output", help="Output directory")
    parser.add_argument("--batch", action="store_true", help="Process all PDFs in folder")
    args = parser.parse_args()

    if args.batch:
        results = run_batch(args.input, args.output)
        if not results or any(item["status"] == "error" for item in results):
            raise SystemExit(1)
    else:
        try:
            run_pipeline(args.input, args.output)
        except (ValueError, FileNotFoundError) as exc:
            parser.error(str(exc))
