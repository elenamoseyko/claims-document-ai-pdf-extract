"""Print a synthetic four-page report from the public Company ABC example.

Only the report author needs Excel. Run tools.extract_sample separately to
rebuild the demo's extraction from just the printed PDF.
"""

from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfgen.canvas import Canvas

from demo_from_excel import excel_to_long

ROOT = Path(__file__).resolve().parents[1]
PLANS = ["HMO/POS", "PPO", "Medicaid", "Medicare"]
WIDTH, HEIGHT = 792, 545
INK, TEAL, MUTED = "#162c46", "#08796d", "#4c6476"
COLUMNS = [36, 125, 205, 310, 385, 488, 562, 669, 756]


def create(path, data):
    pdf = Canvas(str(path), pagesize=(WIDTH, HEIGHT), pageCompression=0, invariant=1)
    pdf.setTitle("Company ABC | 2018 medical claims and enrollment | Synthetic report")
    pdf.setAuthor("Elena Moseyko")

    def write(x, y, value, size=10, color=INK, bold=False, right=False):
        pdf.setFillColor(HexColor(color))
        pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        (pdf.drawRightString if right else pdf.drawString)(x, y, value)

    def box(x, y, w, h, color):
        pdf.setFillColor(HexColor(color))
        pdf.rect(x, y, w, h, stroke=0, fill=1)

    for number, lob in enumerate(PLANS, 1):
        subset = data[data.lob == lob]
        box(36, 502, 9, 9, TEAL)
        write(52, 502, "COMPANY ABC    /    BENEFITS ANALYTICS", 10, TEAL, True)
        write(756, 502, f"SYNTHETIC REPORT      /      {number} OF 4", 9, MUTED, True, True)
        write(36, 462, "Medical claims and enrollment", 25, INK, True)
        write(756, 462, lob, 20, TEAL, True, True)
        write(
            36,
            438,
            "January - December 2018     /     Monthly paid claims in USD     /     One enrollment count per month",
            11,
            MUTED,
        )
        y = 414
        height = 25
        headings = ["Month", "Members", "A paid", "A PMPM", "B paid", "B PMPM", "C paid", "C PMPM"]
        box(36, y - height, 720, height, INK)
        for j, field in enumerate(headings):
            write(COLUMNS[j + 1] - 10 if j else 46, y - 16, field, 10, "#ffffff", True, bool(j))
        for k, (month, group) in enumerate(subset.groupby("month"), 1):
            group = group.sort_values("provider")
            if (
                group.provider.tolist() != ["Provider A", "Provider B", "Provider C"]
                or group.members.nunique() != 1
            ):
                raise ValueError("Unexpected provider or enrollment panel")
            bottom = y - (k + 1) * height
            if k % 2 == 0:
                box(36, bottom, 720, height, "#f2f6fa")
            values = [month.strftime("%b %Y"), f"{int(group.members.iloc[0]):,}"]
            for row in group.itertuples():
                values += [f"{row.paid_claims:,.2f}", f"{row.pmpm:.4f}"]
            for j, value in enumerate(values):
                write(COLUMNS[j + 1] - 10 if j else 46, bottom + 8, value, 10, INK, j == 0, bool(j))
        pdf.setStrokeColor(HexColor("#c2d0dc"))
        pdf.setLineWidth(0.45)
        for x in COLUMNS:
            pdf.line(x, y - height * 13, x, y)
        for j in range(14):
            pdf.line(36, y - j * height, 756, y - j * height)
        write(
            36,
            63,
            "PMPM is the amount paid per member per month. A, B and C identify providers with shared enrollment.",
            10,
            MUTED,
        )
        write(
            36,
            46,
            "Displayed rates are rounded to four decimals. Use paid amounts and enrollment for totals.",
            10,
            MUTED,
        )
        write(
            36,
            29,
            "Illustrative data. Payment cutoffs and later adjustments are unavailable.",
            9,
            TEAL,
            True,
        )
        pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    create(
        ROOT / "docs/company-abc.pdf",
        excel_to_long(ROOT / "data/Company_ABC_2018_Claims_and_Enrollment_Data.xlsx"),
    )
