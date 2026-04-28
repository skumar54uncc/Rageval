/** Minimal RFC-style CSV row parser (handles quotes). */
export function parseCsv(text: string): string[][] {
  const lines: string[] = [];
  let cur = "";
  let quote = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (c === '"') quote = !quote;
    else if ((c === "\n" || c === "\r") && !quote) {
      if (c === "\r" && text[i + 1] === "\n") i++;
      lines.push(cur);
      cur = "";
    } else {
      cur += c;
    }
  }
  if (cur.length) lines.push(cur);
  const rows = lines.filter((l) => l.trim().length > 0).map(parseCsvLine);
  return rows;
}

function parseCsvLine(line: string): string[] {
  const out: string[] = [];
  let cell = "";
  let quote = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (c === '"') {
      quote = !quote;
      continue;
    }
    if (c === "," && !quote) {
      out.push(cell);
      cell = "";
    } else {
      cell += c;
    }
  }
  out.push(cell);
  return out.map((s) => s.trim());
}

export function rowsToRecords(rows: string[][]): Record<string, string>[] {
  if (rows.length < 2) return [];
  const header = rows[0];
  return rows.slice(1).map((r) => {
    const o: Record<string, string> = {};
    header.forEach((h, i) => {
      o[h] = r[i] ?? "";
    });
    return o;
  });
}

export function parseNumber(v: string | undefined): number | null {
  if (v === undefined || v === null || v === "" || v === "nan") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}
