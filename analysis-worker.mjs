export function summarizeCSV(text) {
  if (text.length > 500000) throw Error('CSV limit is 500,000 characters.');
  const rows = [];
  let row = [],
    cell = '',
    quoted = false,
    closed = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (ch === '"') {
        quoted = false;
        closed = true;
      } else cell += ch;
    } else if (ch === ',' || ch === '\n' || ch === '\r') {
      row.push(cell);
      cell = '';
      closed = false;
      if (ch !== ',') {
        if (ch === '\r' && text[i + 1] === '\n') i++;
        rows.push(row);
        row = [];
      }
    } else if (ch === '"' && !cell && !closed) quoted = true;
    else {
      if (closed || ch === '"') throw Error('Unexpected character near a quote.');
      cell += ch;
    }
  }
  if (quoted) throw Error('Unclosed quoted field.');
  if (row.length || cell || closed) {
    row.push(cell);
    rows.push(row);
  }
  const [headers, ...data] = rows;
  if (!data.length || data.some((r) => r.length !== headers.length))
    throw Error('Use a header and equal-width data rows.');
  return headers.map((name, col) => {
    const values = data
      .map((r) => r[col].trim())
      .filter(Boolean)
      .map(Number);
    if (!values.length || values.some((v) => !Number.isFinite(v)))
      return [name, String(data.length), '—', '—', '—'];
    let sum = 0,
      min = Infinity,
      max = -Infinity;
    for (const v of values) {
      min = Math.min(min, v);
      max = Math.max(max, v);
      sum += v / values.length;
    }
    return [
      name,
      String(values.length),
      String(min),
      String(max),
      String(Number(sum.toPrecision(8))),
    ];
  });
}
if (typeof self !== 'undefined' && typeof document === 'undefined')
  self.onmessage = (e) => {
    try {
      self.postMessage({ rows: summarizeCSV(e.data) });
    } catch (err) {
      self.postMessage({ error: err.message });
    }
  };
