# Claims Document AI

**[Open Healthcare Claims Intelligence at Document Processing](https://elenamoseyko.github.io/claims-document-ai-pdf-extract/)** · [Review three exceptions](https://elenamoseyko.github.io/claims-ai-agent/#validation) · [View the synthetic PDF](docs/company-abc.pdf)

The source document is the starting point. Inspect a monthly claims table, trace its fields to structured records, correct a review draft and investigate a December decline. No Python installation or API key is required to use the public demo.

This repository owns the **document and extraction** portion of a shared application. [Claims AI Agent](https://github.com/elenamoseyko/claims-ai-agent) hosts the six-section interface, PMPM analysis, review rules, analyst brief and Excel and JSON exports. Both GitHub Pages links open the same application at different stages.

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
