# Claims Document AI

Convert text-based claims PDFs into structured JSON, an Excel exhibit and a Markdown summary for analyst review. The pipeline extracts text and tables with pdfplumber, uses Claude to identify and structure records, then checks dates, enrollment and spending before export.

[View the sample Excel exhibit](output/demo_exhibit.xlsx) · [Explore the analysis agent](https://github.com/elenamoseyko/claims-ai-agent)

## Run the offline demo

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

## Tests

The tests use simulated Claude responses and run without an API key.

```bash
python -m unittest discover -s tests -v
```
