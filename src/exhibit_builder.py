"""
src/exhibit_builder.py
=======================
Converts a normalised long-format DataFrame into a styled Excel exhibit.
Reuses the same openpyxl patterns as agentic-claims-analyst for consistency.
"""

from pathlib import Path

import openpyxl
import pandas as pd
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .normalizer import enrollment_by_lob

NAVY = "1F3864"
BLUE = "2E75B6"
GREY = "D6E4F0"
WHITE = "FFFFFF"


def build_exhibit_from_df(df: pd.DataFrame, output_path: str, source_pdf: str = "") -> str:
    """
    Build a formatted Excel exhibit workbook from a normalised DataFrame.
    Returns the resolved output path.
    """
    if df.empty:
        raise ValueError("Cannot build an exhibit without records")

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    monthly = _monthly_rows(df)

    wb = openpyxl.Workbook()
    _build_cover_sheet(wb, df, source_pdf)
    _build_pmpm_summary(wb, monthly)
    _build_detail_sheet(wb, monthly)

    if "Sheet" in wb.sheetnames:
        del wb["Sheet"]

    path = str(Path(output_path).resolve())
    wb.save(path)
    return path


def _monthly_rows(df):
    """Combine itemized EOB payments without double counting monthly totals."""
    keys = ["month", "lob", "provider"]
    if not df.duplicated(keys).any():
        return df
    rows = []
    for _, group in df.groupby(keys, sort=False):
        values = group.dropna(subset=["pmpm", "paid_claims"], how="all")
        row = (values if len(values) else group).iloc[0].copy()
        if len(values) > 1:
            if (
                "data_type" not in values
                or not values["data_type"].eq("eob_line").all()
                or values["paid_claims"].isna().any()
            ):
                raise ValueError("Review duplicate monthly spending records before building the exhibit")
            row["paid_claims"] = values["paid_claims"].sum()
            row["pmpm"] = row["paid_claims"] / row["members"] if row["members"] > 0 else None
        rows.append(row)
    return pd.DataFrame(rows)


def _build_cover_sheet(wb, df: pd.DataFrame, source_pdf: str):
    ws = wb.create_sheet("Cover")

    ws.merge_cells("A1:F1")
    c = ws["A1"]
    c.value = "Medical Claims and Enrollment Analysis"
    c.font = Font(bold=True, size=16, color=WHITE)
    c.fill = PatternFill("solid", fgColor=NAVY)
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 35

    membership = enrollment_by_lob(df)
    monthly = membership.groupby(level="month").sum(min_count=1)
    average = monthly.mean() if membership.notna().all() else None
    details = [
        ("Source", source_pdf or "N/A"),
        ("Reported months", df["month"].nunique()),
        ("Records", f"{len(df):,}"),
        ("Date Range", f"{df['month'].min().strftime('%b %Y')} – {df['month'].max().strftime('%b %Y')}"),
        ("LOBs", ", ".join(df["lob"].dropna().unique())),
        ("Providers", ", ".join(df["provider"].dropna().unique())),
        ("Average monthly enrollment", average if average is not None else "N/A"),
    ]

    for r, (label, value) in enumerate(details, 3):
        ws.cell(r, 1, label).font = Font(bold=True)
        ws.cell(r, 2, value)
        ws.cell(r, 1).fill = PatternFill("solid", fgColor=GREY)

    ws["B9"].number_format = "#,##0"
    ws.column_dimensions["A"].width = 32
    ws.column_dimensions["B"].width = 68


def _build_pmpm_summary(wb, df: pd.DataFrame):
    ws = wb.create_sheet("Exhibit 1 - PMPM Summary")

    _header_block(ws, "PMPM Trend Summary — All Lines of Business")

    providers = df["provider"].dropna().unique().tolist()
    months = sorted(df["month"].unique())

    # Build pivot: weighted avg PMPM per provider per month
    pivot_rows = []
    for month in months:
        sub = df[df["month"] == month]
        row = {"Month": pd.Timestamp(month).strftime("%b %Y")}
        for p in providers:
            psub = sub[sub["provider"] == p].dropna(subset=["members", "pmpm"])
            if not psub.empty and psub["members"].sum() > 0:
                wpmpm = (psub["pmpm"] * psub["members"]).sum() / psub["members"].sum()
            else:
                wpmpm = None
            row[p] = float(wpmpm) if pd.notna(wpmpm) else None
        pivot_rows.append(row)

    start = 5
    headers = ["Month"] + providers
    _write_header(ws, start, 1, headers)

    for r, row in enumerate(pivot_rows, start + 1):
        ws.cell(r, 1, row["Month"]).alignment = Alignment(horizontal="center")
        for c, p in enumerate(providers, 2):
            cell = ws.cell(r, c, row.get(p))
            cell.number_format = '"$"#,##0.00'
            cell.alignment = Alignment(horizontal="right")
            if r % 2 == 0:
                cell.fill = PatternFill("solid", fgColor=GREY)

    _set_widths(ws, {i: 18 for i in range(1, len(providers) + 2)})

    # Line chart
    if not providers or all(row[p] is None for row in pivot_rows for p in providers):
        ws.cell(
            start + len(pivot_rows) + 2, 1, "Weighted PMPM unavailable without enrollment and spending."
        )
        return
    chart = LineChart()
    chart.title = "PMPM Trend by Provider"
    chart.y_axis.title = "PMPM ($)"
    chart.height = 12
    chart.width = 22
    chart.style = 10

    # Add all provider series at once using add_data
    data = Reference(
        ws, min_col=2, max_col=1 + len(providers), min_row=start, max_row=start + len(pivot_rows)
    )
    chart.add_data(data, titles_from_data=True)
    cats = Reference(ws, min_col=1, max_col=1, min_row=start + 1, max_row=start + len(pivot_rows))
    chart.set_categories(cats)
    ws.add_chart(chart, f"{get_column_letter(max(6, len(providers) + 3))}{start}")


def _build_detail_sheet(wb, df: pd.DataFrame):
    ws = wb.create_sheet("Exhibit 2 - LOB Detail")
    _header_block(ws, "Detailed PMPM by Line of Business & Provider")

    lobs = df["lob"].dropna().unique().tolist()
    providers = df["provider"].dropna().unique().tolist()
    months = sorted(df["month"].unique())

    members = enrollment_by_lob(df)

    # Write sub-tables per LOB stacked vertically
    current_row = 5
    for lob in lobs:
        sub = df[df["lob"] == lob]

        ws.merge_cells(
            start_row=current_row, start_column=1, end_row=current_row, end_column=len(providers) + 2
        )
        c = ws.cell(current_row, 1, lob)
        c.font = Font(bold=True, color=WHITE, size=11)
        c.fill = PatternFill("solid", fgColor=BLUE)
        c.alignment = Alignment(horizontal="center")
        current_row += 1

        _write_header(ws, current_row, 1, ["Month", "Members"] + providers)
        current_row += 1

        for month in months:
            msub = sub[sub["month"] == month]
            ws.cell(current_row, 1, pd.Timestamp(month).strftime("%b %Y"))
            enrolled = members.get((month, lob))
            ws.cell(current_row, 2, int(enrolled) if pd.notna(enrolled) else None)
            ws.cell(current_row, 2).number_format = "#,##0"
            for c, p in enumerate(providers, 3):
                psub = msub[msub["provider"] == p]
                val = (
                    float(psub["pmpm"].iloc[0])
                    if not psub.empty and psub["pmpm"].notna().any()
                    else None
                )
                cell = ws.cell(current_row, c, val)
                cell.number_format = '"$"#,##0.00'
                if current_row % 2 == 0:
                    cell.fill = PatternFill("solid", fgColor=GREY)
            current_row += 1

        current_row += 2  # spacing between LOB blocks

    _set_widths(ws, {i: 14 for i in range(1, 8)})


# ── Helpers ────────────────────────────────────────────────────────────────────
def _header_block(ws, title: str):
    ws.merge_cells("A1:G1")
    c = ws["A1"]
    c.value = title
    c.font = Font(bold=True, size=13, color=WHITE)
    c.fill = PatternFill("solid", fgColor=NAVY)
    c.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24


def _write_header(ws, row: int, start_col: int, headers: list):
    for c, h in enumerate(headers, start_col):
        cell = ws.cell(row, c, h)
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(horizontal="center")


def _set_widths(ws, widths: dict):
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width
