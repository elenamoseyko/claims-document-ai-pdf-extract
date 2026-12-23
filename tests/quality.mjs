import assert from "node:assert/strict"
import { test } from "node:test"
import { readFileSync } from "node:fs"
import { createHash } from "node:crypto"
import { qualityReport, verifyQuality, routeFields, reviewCsv } from "../docs/quality.mjs"

const load = (name) => readFileSync(new URL("../docs/" + name, import.meta.url))
const ppo = JSON.parse(load("extracted.json")).pages[1].rows
const doc = verifyQuality(JSON.parse(load("quality.json")), ppo)

test("All five PDFs match the scored files and the PPO slice has 96 cells", () => {
  for (const s of doc.samples) {
    assert.equal(createHash("sha256").update(load(s.file)).digest("hex"), s.sha256)
    const a = qualityReport(doc, s.file)
    assert.equal(a.cells.length, 96)
    assert.equal(
      a.correct,
      s.correct.reduce((v, x) => v + x, 0),
    )
    assert.equal(a.correct + a.hits + a.misses, 96)
    assert.equal(a.fields.length, 8)
  }
  const bad = structuredClone(doc)
  bad.samples[1].rows[0][1] = "1"
  assert.throws(() => verifyQuality(bad, ppo))
  assert.throws(() => verifyQuality(doc, ppo.slice(1)))
})
test("Review checks are independent of truth and costs are visible", () => {
  const raw = qualityReport(doc, "fax.pdf", 85, {}, false)
  const checked = qualityReport(doc, "fax.pdf")
  assert.deepEqual([raw.correct, raw.flagged, raw.hits, raw.misses], [71, 41, 21, 4])
  assert.deepEqual([checked.correct, checked.flagged, checked.hits, checked.misses], [71, 65, 25, 0])
  const fake = structuredClone(doc)
  fake.truth[0][0] = "altered"
  assert.deepEqual(routeFields(fake.samples[4]), routeFields(doc.samples[4]))
  for (let i = 0; i <= 100; i += 5) {
    const baseline = qualityReport(doc, "fax.pdf", i, {}, false)
    const full = qualityReport(doc, "fax.pdf", i)
    assert.ok(full.hits >= baseline.hits && full.flagged >= baseline.flagged)
    assert.equal(
      full.flagged,
      full.fields.reduce((n, x) => n + x.flagged, 0),
    )
  }
})
test("Corrections keep the frozen prediction and stay within a document", () => {
  const corrected = { "fax.pdf:0": "Jan 2018" }
  const r = qualityReport(doc, "fax.pdf", 85, corrected)
  assert.equal(r.adjusted, 72)
  assert.equal(r.correct, 71)
  assert.equal(r.pending, 64)
  assert.equal(qualityReport(doc, "scan.pdf", 85, corrected).reviewed, 0)
  assert.equal(reviewCsv(r).trim().split("\n").length, 97)
  assert.throws(() => qualityReport(doc, "fax.pdf", 101))
  assert.throws(() => qualityReport(doc, "other.pdf"))
})
