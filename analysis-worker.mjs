export function analyseCSV(text) {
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
  const distributions = [];
  const profiles = [];
  const summaries = headers.map((name, col) => {
    const values = data
      .map((r) => r[col].trim())
      .filter(Boolean)
      .map(Number);
    const profile = {
      name,
      missing: data.length - values.length,
      median: null,
      q1: null,
      q3: null,
    };
    profiles.push(profile);
    if (!values.length || values.some((v) => !Number.isFinite(v)))
      return [name, String(values.length), '—', '—', '—'];
    values.sort((a, b) => a - b);
    // Linear interpolation at (n - 1) p, as in R type 7.
    function percentile(p) {
      const index = (values.length - 1) * p;
      const lower = Math.floor(index);
      const fraction = index - lower;
      if (!fraction || values[lower] === values[lower + 1]) return values[lower];
      return values[lower] * (1 - fraction) + values[lower + 1] * fraction;
    }
    profile.median = percentile(0.5);
    profile.q1 = percentile(0.25);
    profile.q3 = percentile(0.75);
    let sum = 0,
      min = Infinity,
      max = -Infinity;
    for (const v of values) {
      min = Math.min(min, v);
      max = Math.max(max, v);
      sum += v / values.length;
    }
    const n = min === max ? 1 : Math.min(8, Math.ceil(Math.sqrt(values.length)));
    const bins = Array(n).fill(0);
    for (const value of values) {
      const position = (value / 2 - min / 2) / (max / 2 - min / 2);
      bins[
        n === 1 || !Number.isFinite(position)
          ? 0
          : Math.min(n - 1, Math.max(0, Math.floor(position * n)))
      ]++;
    }
    const edge = (i) => min * (1 - i / n) + max * (i / n);
    distributions.push({
      name,
      bins: bins.map((count, i) => ({ low: edge(i), high: edge(i + 1), count })),
    });
    return [
      name,
      String(values.length),
      String(min),
      String(max),
      String(Number(sum.toPrecision(8))),
    ];
  });
  return { rows: summaries, distributions, profiles };
}
export function summarizeCSV(text) {
  return analyseCSV(text).rows;
}
if (typeof self !== 'undefined' && typeof document === 'undefined')
  self.onmessage = (e) => {
    try {
      self.postMessage(analyseCSV(e.data));
    } catch (err) {
      self.postMessage({ error: err.message });
    }
  };
