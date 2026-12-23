"""Read the four reports without consulting the workbook, then score against its PPO cells."""

import csv
import hashlib
import io
import itertools
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pdfplumber
import pypdfium2 as pdfium

from tools.make_formats import DOCS, DPI, HEAD, STRESS_DPI, gold
from tools.make_sample import COLUMNS


def read_grid(path):
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[1]
        header, *body = page.extract_table()
        if header != HEAD or "PPO" not in page.extract_text().split():
            raise ValueError("PPO grid expected")
        return body


def read_ledger(path):
    with pdfplumber.open(path) as pdf:
        header, *body = pdf.pages[0].extract_table()
        if (
            header != ["Month", "Provider", "Members", "Paid USD", "PMPM"]
            or len(body) != 36
        ):
            raise ValueError("Expected 36 ledger lines")
    groups = {}
    for month, provider, members, paid, rate in body:
        row = groups.setdefault(month, [month, members] + [None] * 6)
        if provider not in ("A", "B", "C") or row[1] != members:
            raise ValueError("Unrecognized provider or conflicting exposure")
        i = 2 + 2 * "ABC".index(provider)
        if row[i] is not None:
            raise ValueError("Duplicate ledger record")
        row[i : i + 2] = [paid, rate]
    return list(groups.values())


def read_matrix(path):
    with pdfplumber.open(path) as pdf:
        panels = pdf.pages[0].extract_tables()
        if len(panels) != 2:
            raise ValueError("Expected two half years")
    result = []
    for panel in panels:
        if [r[0] for r in panel] != HEAD or any(len(r) != 7 for r in panel):
            raise ValueError("Incomplete matrix")
        result.extend(list(v) for v in zip(*(r[1:] for r in panel), strict=True))
    return result


def recognize(cell):
    # Use raw recognition rather than a dictionary of allowed cell values.
    pixels = io.BytesIO()
    cell.save(pixels, format="PNG")
    proc = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "7", "tsv"],
        input=pixels.getvalue(),
        capture_output=True,
        check=True,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        timeout=30,
    )
    lines = csv.DictReader(
        io.StringIO(proc.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE
    )
    words = [w for w in lines if w["level"] == "5" and w.get("text", "").strip()]
    return (
        " ".join(w["text"] for w in words),
        round(min((float(w["conf"]) for w in words), default=0), 1),
    )


def read_scan(path):
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 1 or pdf.pages[0].chars or len(pdf.pages[0].images) != 1:
            raise ValueError("Expected a single image without searchable text")
    with pdfium.PdfDocument(path) as src:
        page = src[0]
        image = page.render(scale=4, grayscale=True).to_pil()
        cells = []
        for r in range(12):
            top = 545 - 414 + 25 * (r + 1)
            for x, y in itertools.pairwise(COLUMNS):
                cells.append(
                    image.crop(
                        ((x + 3) * 4, (top + 3) * 4, (y - 3) * 4, (top + 22) * 4)
                    )
                )
        with ThreadPoolExecutor(max_workers=4) as pool:
            words = list(pool.map(recognize, cells))
    return [[x[0] for x in words[i : i + 8]] for i in range(0, 96, 8)], [
        x[1] for x in words
    ]


def build(out=DOCS):
    extracted = []
    for name, title, read in [
        ("company-abc", "Monthly grid", read_grid),
        ("ledger", "Provider ledger", read_ledger),
        ("matrix", "Half-year matrix", read_matrix),
        ("scan", f"Scan · {DPI} dpi", read_scan),
        ("fax", f"Scan · {STRESS_DPI} dpi", read_scan),
    ]:
        pdf = out / (name + ".pdf")
        data = read(pdf)
        rows, confidence = data if name in {"scan", "fax"} else (data, None)
        if len(rows) != 12 or any(len(r) != 8 or None in r for r in rows):
            raise ValueError("Incomplete normalized layout")
        extracted.append(
            {
                "file": pdf.name,
                "title": title,
                "page": 2 if name == "company-abc" else 1,
                "rows": rows,
                "confidence": confidence,
                "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
            }
        )
    truth = gold()
    for sample in extracted:
        matches = [
            sum(a[j] == b[j] for a, b in zip(truth, sample["rows"], strict=True))
            for j in range(8)
        ]
        sample["correct"] = matches
        print(sample["file"], matches, sum(matches), "/ 96")
    version = subprocess.check_output(
        ["tesseract", "--version"], text=True
    ).splitlines()[0]
    doc = {
        "plan": "PPO",
        "year": 2018,
        "columns": HEAD,
        "truth": truth,
        "samples": extracted,
        "engine": version,
    }
    (out / "quality.json").write_text(
        json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return doc


if __name__ == "__main__":
    build()
