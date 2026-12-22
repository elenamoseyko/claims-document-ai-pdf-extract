// Dedicated reader for the shipped, uncompressed ReportLab template only.
// The browser reads the actual PDF text operators. The separate pdfplumber
// snapshot lets us reject changed ordering or content before analysis.
export const months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")
export const plans = ["HMO/POS", "PPO", "Medicaid", "Medicare"]
export const providers = ["Provider A", "Provider B", "Provider C"]
export const headings = ["Month", "Members", "A paid", "A PMPM", "B paid", "B PMPM", "C paid", "C PMPM"]
export const number = (value) => Number(String(value).replaceAll(",", ""))

export function readSample(bytes, reference) {
  const text = new TextDecoder("latin1").decode(bytes)
  if (!text.startsWith("%PDF-") || !text.trimEnd().endsWith("%%EOF"))
    throw Error("Incomplete sample PDF")
  const streams = [...text.matchAll(/\bstream\r?\n([\s\S]*?)endstream/g)]
  if (
    streams.length !== 4 ||
    reference.pages.length !== 4 ||
    headings.some((h, i) => reference.columns[i] !== h)
  )
    throw Error("Unexpected sample layout")
  const pages = streams.map(([_, stream], p) => {
    const cells = [...stream.matchAll(/\(([^()\\]*)\)\s+Tj\b/g)].map((m) => m[1])
    const plan = plans[p],
      first = cells.indexOf("Month")
    const ref = reference.pages[p]
    if (
      !cells.includes(plan) ||
      first < 0 ||
      headings.some((h, j) => cells[first + j] !== h) ||
      ref.plan !== plan ||
      ref.page !== p + 1 ||
      ref.rows.length !== 12
    )
      throw Error("Unexpected page headers")
    const rows = months.map((month, i) => {
      const start = first + 8 * (i + 1)
      const row = cells.slice(start, start + 8)
      if (
        row.length !== 8 ||
        row[0] !== month + " 2018" ||
        ref.rows[i].length !== 8 ||
        row.some((v, j) => v !== ref.rows[i][j])
      )
        throw Error("PDF and independent extraction differ")
      return row
    })
    return { plan, page: p + 1, rows }
  })
  return pages
}

export function toRecords(pages) {
  if (pages.length !== 4) throw Error("Missing plan")
  return pages.flatMap(({ plan, rows, page }, p) => {
    if (plan !== plans[p] || page !== p + 1 || rows.length !== months.length)
      throw Error("Unexpected grouping")
    return rows.flatMap((row, m) => {
      const members = number(row[1])
      if (row[0] !== months[m] + " 2018" || !Number.isSafeInteger(members) || members <= 0)
        throw Error("Missing enrollment or date")
      return providers.map((provider, j) => {
        const raw = row[2 + 2 * j],
          rate = row[3 + 2 * j]
        const cents = Math.round(number(raw) * 100)
        if (
          !/^[\d,]+\.\d{2}$/.test(raw) ||
          !/^\d+\.\d{4}$/.test(rate) ||
          !Number.isSafeInteger(cents) ||
          Math.abs(cents / 100 / members - number(rate)) > 0.000050001
        )
          throw Error("Check paid amount against printed PMPM")
        return {
          month: "2018-" + String(m + 1).padStart(2, "0"),
          lob: plan,
          provider,
          members,
          paidCents: cents,
          printedPmpm: number(rate),
          page,
          row: m + 1,
        }
      })
    })
  })
}
