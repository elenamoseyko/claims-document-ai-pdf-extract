import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { readSample, toRecords } from "../docs/reader.mjs"
const read = (n) => readFileSync(new URL("../docs/" + n, import.meta.url))
const pdf = read("company-abc.pdf")
const tables = JSON.parse(read("extracted.json"))
test("Browser and pdfplumber agree on 384 table cells", () => {
  const pages = readSample(pdf, tables)
  assert.deepEqual(pages, tables.pages)
  const rows = toRecords(pages)
  assert.equal(rows.length, 144)
  assert.equal(
    rows.reduce((total, r) => total + r.paidCents, 0),
    2965890652,
  )
  assert.equal(rows.filter((r) => !r.paidCents).length, 9)
})
test("A truncated PDF, changed reference or missing page stops processing", () => {
  assert.throws(() => readSample(pdf.subarray(0, 18000), tables))
  const missing = structuredClone(tables)
  missing.pages.pop()
  assert.throws(() => readSample(pdf, missing))
  const changed = structuredClone(tables)
  changed.pages[1].rows[11][4] = "266,276.80"
  assert.throws(() => readSample(pdf, changed))
  assert.throws(() => toRecords(changed.pages))
})
