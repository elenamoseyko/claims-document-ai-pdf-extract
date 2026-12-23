import { headings, months, number } from "./reader.mjs"

const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
const grid = (rows) =>
  Array.isArray(rows) &&
  rows.length === 12 &&
  rows.every((row) => Array.isArray(row) && row.length === 8 && row.every((x) => typeof x === "string"))

export function verifyQuality(data, reference) {
  const files = ["company-abc.pdf", "ledger.pdf", "matrix.pdf", "scan.pdf", "fax.pdf"]
  if (
    data.plan !== "PPO" ||
    data.year !== 2018 ||
    !same(data.columns, headings) ||
    !grid(data.truth) ||
    !same(reference, data.truth) ||
    data.samples.length !== files.length
  )
    throw Error("Expected verified PPO cells")
  data.samples.forEach((s, i) => {
    if (s.file !== files[i] || s.page !== (i === 0 ? 2 : 1) || !grid(s.rows))
      throw Error("Invalid sample grid")
    if (
      i < 3
        ? s.confidence !== null
        : !Array.isArray(s.confidence) ||
          s.confidence.length !== 96 ||
          s.confidence.some((v) => !Number.isFinite(v) || v < 0 || v > 100)
    )
      throw Error("Confidence scores are missing or invalid")
    const hits = headings.map((_, j) => s.rows.filter((r, m) => r[j] === data.truth[m][j]).length)
    if (!same(hits, s.correct)) throw Error("Inconsistent match counts")
  })
  return data
}
const fmt = [null, /^\d{1,3}(,\d{3})*$/, /^\d{1,3}(,\d{3})*\.\d{2}$/, /^\d+\.\d{4}$/]

// Routing has no access to labels or workbook values.
export function routeFields(sample, cutoff = 85, checks = true) {
  if (!Number.isInteger(cutoff) || cutoff < 0 || cutoff > 100)
    throw RangeError("Invalid confidence threshold")
  return sample.rows.flatMap((row, m) => {
    const cells = row.map((raw, j) => {
      const index = m * 8 + j
      const score = sample.confidence?.[index] ?? null
      const reasons = []
      if (score != null && score < cutoff) reasons.push("Low confidence")
      if (
        checks &&
        (j === 0
          ? raw !== months[m] + " 2018"
          : !fmt[j === 1 ? 1 : 2 + (j % 2)].test(raw) || (j === 1 && number(raw) <= 0))
      )
        reasons.push(j === 0 ? "Month order" : "Field format")
      return { index, raw, field: headings[j], month: months[m], score, reasons }
    })
    if (checks)
      for (const j of [2, 4, 6]) {
        const ratio = number(row[j]) / number(row[1])
        const gap = ratio - number(row[j + 1])
        if (!Number.isFinite(gap) || Math.abs(gap) > 0.000050001) {
          for (const k of [1, j, j + 1])
            if (!cells[k].reasons.includes("PMPM check")) cells[k].reasons.push("PMPM check")
        }
      }
    return cells
  })
}

export function qualityReport(data, file = "fax.pdf", cutoff = 85, decisions = {}, checks = true) {
  const sample = data.samples.find((s) => s.file === file)
  if (!sample) throw Error("Unknown document")
  const cells = routeFields(sample, cutoff, checks).map((c) => {
    const expected = data.truth[Math.floor(c.index / 8)][c.index % 8]
    const reviewed = decisions[file + ":" + c.index] === expected
    return { ...c, expected, reviewed, match: expected === c.raw, routed: c.reasons.length > 0 }
  })
  const flagged = cells.filter((c) => c.routed)
  const errors = cells.filter((c) => !c.match)
  const hits = errors.filter((c) => c.routed).length
  const fields = headings.map((label, j) => {
    const group = cells.filter((c) => c.index % 8 === j)
    return {
      label,
      matched: group.filter((c) => c.match).length,
      flagged: group.filter((c) => c.routed).length,
      missed: group.filter((c) => !c.match && !c.routed).length,
    }
  })
  return {
    sample,
    cutoff,
    checks,
    cells,
    fields,
    correct: cells.length - errors.length,
    flagged: flagged.length,
    hits,
    misses: errors.length - hits,
    pending: flagged.filter((c) => !c.reviewed).length,
    reviewed: cells.filter((c) => c.reviewed).length,
    adjusted: cells.filter((c) => c.reviewed || c.match).length,
  }
}

export function reviewCsv(report) {
  const rows = [
    [
      "File",
      "Confidence threshold",
      "Use checks",
      "Month",
      "Field",
      "Extracted",
      "Reference",
      "Confidence",
      "Exact match",
      "Flagged",
      "Reason",
      "Verified value",
    ],
    ...report.cells.map((c) => [
      report.sample.file,
      report.cutoff,
      report.checks,
      c.month,
      c.field,
      c.raw,
      c.expected,
      c.score,
      c.match,
      c.routed,
      c.reasons.join(" / "),
      c.reviewed ? c.expected : "",
    ]),
  ]
  const quote = (v) => {
    const text = String(v ?? "")
    return '"' + (/^[=+@\-\t\r]/.test(text) ? "'" : "") + text.replaceAll('"', '""') + '"'
  }
  return rows.map((r) => r.map(quote).join(",")).join("\r\n") + "\r\n"
}
