# Claims Document AI

**[Open Healthcare Claims Intelligence at Document Processing](https://elenamoseyko.github.io/claims-document-ai-pdf-extract/)** · [Compare PDF layouts and OCR](https://elenamoseyko.github.io/claims-ai-agent/#quality) · [Review three exceptions](https://elenamoseyko.github.io/claims-ai-agent/#validation) · [View the synthetic PDF](docs/company-abc.pdf)

The source document is the starting point. Inspect a monthly claims table, trace its fields to structured records, correct a review draft and investigate a December decline. No Python installation or API key is required to use the public demo.

This repository owns the **document and extraction** portion of a shared application. [Claims AI Agent](https://github.com/elenamoseyko/claims-ai-agent) hosts the shared interface, PMPM analysis, review rules, analyst brief and Excel and JSON exports. Both GitHub Pages links open the same application at different stages.

## What the visitor can verify

The four-page synthetic report was constructed from public Company ABC sample aggregates. Each page represents one line of business. Every monthly row contains shared enrollment and three providers' paid claims and printed rates. The application reads the shipped PDF's text operators and checks all 384 body cells against the [independent pdfplumber output](docs/extracted.json). It stops on a missing page, an unexpected layout or a cell mismatch.

| Source control | Verified sample |
| --- | ---: |
| Pages and monthly plan rows | 4 and 48 |
| Provider observations | 144 |
| Member-months counted once per plan | 1,171,448 |
| Reported zero payments retained | 9 |
| Paid claims | $29,658,906.52 |

The [validation exercise](https://elenamoseyko.github.io/claims-ai-agent/#validation) deliberately introduces three errors into a working copy. The visitor corrects a shifted decimal on page 2, missing enrollment on page 3 and transposed digits on page 4. The transposition falls below the usual 5% discrepancy threshold, which illustrates the value of checking printed cells. Export resumes only after the draft reconciles. These examples do not estimate extraction accuracy.

The [browser reader](docs/reader.mjs) supports the bundled uncompressed template only. It is not a general PDF parser. The optional model workflow below handles other text-based layouts and requires separate evaluation. Neither the source report nor the demo contains individual claim or patient details.

## What changes when the source is a scan?

[Open Extraction Quality](https://elenamoseyko.github.io/claims-ai-agent/#quality). Compare three digital layouts and two image-only versions of the same PPO slice. Each normalizes to 12 monthly rows with eight cells each. The 96-cell denominator covers the month, enrollment and three pairs of payments and printed rates. It is distinct from the full four-page investigation.

| Input | Method | Exact printed cells |
| --- | --- | ---: |
| [Monthly grid, page 2](docs/company-abc.pdf#page=2) | Ruled rows | 96 / 96 |
| [Provider ledger](docs/ledger.pdf) | Group by month and provider, verify shared enrollment | 96 / 96 |
| [Half-year matrix](docs/matrix.pdf) | Transpose two panels | 96 / 96 |
| [Simulated scan, 125 dpi](docs/scan.pdf) | Tesseract OCR | 96 / 96 |
| [Simulated scan, 90 dpi](docs/fax.pdf) | Tesseract OCR | 71 / 96 |

These are fixed, synthetic reports created from the same workbook. A mismatch includes punctuation or whitespace. The [extractor](tools/check_formats.py) reads printed values before consulting the workbook reference. For scans it uses known cell positions to isolate the recognition problem. It cannot locate tables in arbitrary documents. The browser replays the [recorded strings and scores](docs/quality.json) and recomputes metrics locally. OCR is offline.

At an OCR confidence threshold of 85, 41 cells on the lower-resolution scan enter review, including 21 of 25 errors. Adding format, month-order and PMPM consistency checks sends 65 cells to review and catches all 25 errors in this example. The extra workload includes correct fields. A failed rate check flags all three inputs because the arithmetic alone cannot identify the culprit. Confidence is the lowest Tesseract word score in the cell. It is not a calibrated probability. The reference only scores the result and verifies corrections. It never drives routing.

Select a field, compare the PDF and confirm a correction. The CSV preserves raw text, confidence, routing reasons and reviewed values. Corrections are session-only and stay separate from the verified claims dashboard. Neither a high score nor a clean arithmetic check proves a document is correct.

### Rebuild the benchmark

Install Tesseract with its English language data and the Python dependencies below. The recorded run used Tesseract 5.5.0, pypdfium2 5.13.0 and ReportLab 4.4.10. Fonts, rendering and OCR versions can change scores. Inspect any differences before replacing the snapshot.

```bash
python -m pip install -r requirements-demo.txt
python -m tools.make_formats
python -m tools.check_formats
node --test tests/*.mjs
```

The [quality rules](docs/quality.mjs) run with Node or in the shared browser app. To synchronize the demo after review, run `python -m tools.build_demo` from the adjacent Claims AI Agent checkout.

## Reproduce the PDF extraction offline

From the repository root, run the following in a Python 3.11+ environment.

```bash
python -m pip install -r requirements-local.txt
python -m tools.extract_sample
python -m unittest discover -s tests -v
node --test tests/reader.mjs
```

The Python extractor reads only the PDF, validates the table dimensions and monthly sequence, attaches page and row numbers, checks printed PMPM against the paid amount and writes the table snapshot. The browser regression tests use Node.js 20+. To recreate the synthetic document itself, install `requirements-demo.txt` and run `python -m tools.make_sample` before extraction. The workbook is needed only to author that PDF and for the separate Excel example.

## Older Excel example

Use Python 3.11 or newer in a virtual environment. This example starts with the included Excel workbook and exercises normalization and reporting. It skips PDF extraction and requires no API key.

```bash
git clone https://github.com/elenamoseyko/claims-document-ai-pdf-extract.git
cd claims-document-ai-pdf-extract
python -m pip install -r requirements-local.txt
python demo_from_excel.py --input data/Company_ABC_2018_Claims_and_Enrollment_Data.xlsx
```

Open `output/demo_exhibit.xlsx` to see the cover sheet, provider spending trends and monthly detail by line of business. The sample has 144 spending observations and average monthly enrollment of **97,621**.

## Process a PDF

Use approved demo documents only. This mode sends document text, tables and extracted data to Anthropic and can incur charges. Keep identifiable patient information and confidential reports out of this demonstration.

Set `ANTHROPIC_API_KEY` in your environment. The optional `ANTHROPIC_MODEL` setting overrides `claude-sonnet-5-5` for classification, extraction and narrative generation. Supply a text-based PDF at `data/claims.pdf` or substitute its path.

```bash
python -m pip install -r requirements.txt
python -m src.pipeline --input data/claims.pdf --output output
```

To process a folder of PDFs, run `python -m src.pipeline --input data --batch`.

| Output | What to review |
| --- | --- |
| `claims_data.json` | Extracted records, metadata and extraction notes |
| `claims_exhibit.xlsx` | Enrollment, per-member per-month (PMPM) trends and line-of-business detail |
| `claims_report.md` | Generated narrative to check against the source |

## Validation and limits

- Enrollment is shared across providers for each month and line of business. Conflicting counts stop processing. PMPM uses enrollment weights and preserves reported zeros.
- The pipeline flags discrepancies above 5% between paid claims and enrollment multiplied by PMPM. Missing enrollment can leave weighted values blank.
- Scans require OCR before processing. Split documents that exceed 48,000 characters of extracted text and tables. Empty records, invalid dates and incomplete model responses stop export.
- Review the source PDF and validation warnings before using the results. The checks cannot establish that every source row was extracted correctly.

## Optional workflow tests

The tests use simulated Claude responses and run without an API key.

```bash
python -m unittest discover -s tests -v
```
