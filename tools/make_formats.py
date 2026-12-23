"""Build two digital layouts and a raster-only scan of the original PPO page."""

from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from demo_from_excel import excel_to_long
from tools.make_sample import INK, MUTED, TEAL

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HEAD = ["Month", "Members", "A paid", "A PMPM", "B paid", "B PMPM", "C paid", "C PMPM"]
DPI = 125
STRESS_DPI = 90


def gold():
    df = excel_to_long(ROOT / "data/Company_ABC_2018_Claims_and_Enrollment_Data.xlsx")
    rows = []
    for m, g in df[df.lob == "PPO"].groupby("month"):
        values = [m.strftime("%b %Y"), f"{int(g.members.iloc[0]):,}"]
        for x in g.sort_values("provider").itertuples():
            values.extend([f"{x.paid_claims:,.2f}", f"{x.pmpm:.4f}"])
        rows.append(values)
    if len(rows) != 12 or any(len(r) != 8 for r in rows):
        raise ValueError("Incomplete PPO source")
    return rows


def start(file, title, width, height):
    pdf = Canvas(str(file), pagesize=(width, height), invariant=1)
    pdf.setAuthor("Elena Moseyko")
    pdf.setTitle(title + " | Synthetic Company ABC")
    pdf.setFont("Helvetica-Bold", 10)
    pdf.setFillColor(HexColor(TEAL))
    pdf.drawString(36, height - 36, "COMPANY ABC    /    PPO    /    2018")
    pdf.drawRightString(width - 36, height - 36, "SYNTHETIC DATA     /     USD")
    pdf.setFont("Helvetica-Bold", 21)
    pdf.setFillColor(HexColor(INK))
    pdf.drawString(36, height - 69, title)
    return pdf


def grid(pdf, rows, y, xs, h):
    for i, row in enumerate(rows):
        top = y - i * h
        pdf.setFillColor(HexColor(INK if i == 0 else "#f0f6f7" if i % 2 else "#ffffff"))
        pdf.rect(xs[0], top - h, xs[-1] - xs[0], h, fill=1, stroke=0)
        pdf.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 9)
        pdf.setFillColor(HexColor("#ffffff" if i == 0 else INK))
        for j, cell in enumerate(row):
            pdf.drawRightString(xs[j + 1] - 8, top - (h + 6) / 2, cell)
    pdf.setStrokeColor(HexColor("#c1ccd4"))
    pdf.setLineWidth(0.35)
    for x in xs:
        pdf.line(x, y, x, y - h * len(rows))
    for i in range(len(rows) + 1):
        pdf.line(xs[0], y - i * h, xs[-1], y - i * h)


def finish(pdf, note):
    pdf.setFillColor(HexColor(MUTED))
    pdf.setFont("Helvetica", 9)
    pdf.drawString(36, 30, note)
    pdf.showPage()
    pdf.save()


def build(out=DOCS):
    rows = gold()
    pdf = start(out / "ledger.pdf", "Provider ledger", 612, 792)
    ledger = [["Month", "Provider", "Members", "Paid USD", "PMPM"]]
    for row in rows:
        for j, key in enumerate("ABC"):
            ledger.append([row[0], key, row[1], row[2 + 2 * j], row[3 + 2 * j]])
    grid(pdf, ledger, 698, [36, 137, 222, 326, 469, 576], 17.2)
    finish(
        pdf,
        "One row per provider and month. All providers share the same monthly enrollment.",
    )
    pdf = start(out / "matrix.pdf", "Payments by half year", 792, 600)
    for k in range(2):
        group = rows[k * 6 : (k + 1) * 6]
        table = [[field] + [r[j] for r in group] for j, field in enumerate(HEAD)]
        grid(pdf, table, 503 - k * 229, [36, 144, 246, 348, 450, 552, 654, 756], 25)
    finish(
        pdf,
        "PMPM rates use shared PPO enrollment for providers A, B and C. Jan to Jun above, Jul to Dec below.",
    )
    # Page 2 is the PPO plan. Render as a grayscale image, discarding the text layer.
    with pdfium.PdfDocument(DOCS / "company-abc.pdf") as source:
        page = source[1]
        for name, dpi in [("scan", DPI), ("fax", STRESS_DPI)]:
            raster = page.render(scale=dpi / 72, grayscale=True).to_pil()
            size = page.get_size()
            scan = Canvas(str(out / (name + ".pdf")), pagesize=size, invariant=1)
            scan.setTitle(f"Company ABC | Synthetic {dpi} dpi scan of PPO page 2")
            scan.setAuthor("Elena Moseyko")
            scan.drawImage(ImageReader(raster), 0, 0, *size)
            scan.showPage()
            scan.save()


if __name__ == "__main__":
    build()
