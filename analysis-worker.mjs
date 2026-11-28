export function parseCSV(text) {
  text=String(text).replace(/^\uFEFF/,'');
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
  const [headers,...data]=rows;
  if(!headers?.length||headers.length>100||!data.length||data.length>10000||data.some(r=>r.length!==headers.length))throw Error('Use a header and equal-width data rows, up to 100 columns and 10,000 rows.');
  return {headers,data};
}
export function analyseCSV(text) {
  const {headers,data}=parseCSV(text);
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

export function numericCell(value) {
  if(typeof value==='number')return Number.isFinite(value)&&Math.abs(value)<=1e100?value:null;
  if(typeof value!=='string'||!/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?$/i.test(value.trim()))return null;
  const n=Number(value);
  return Number.isFinite(n)&&Math.abs(n)<=1e100?n:null;
}
export function analyseDataset(headers,data) {
  if(!Array.isArray(headers)||!headers.length||headers.length>100||!Array.isArray(data)||!data.length||data.length>10000||data.some(row=>!Array.isArray(row)||row.length!==headers.length))throw Error('Unsupported table dimensions.');
  const names=headers.map((v,i)=>String(v??'').trim().slice(0,120)||'Column '+(i+1));
  const columns=[];
  const missing=v=>v==null||typeof v==='string'&&!v.trim();
  for(let col=0;col<names.length;col++){
    const values=data.map(r=>r[col]);
    const absent=values.filter(missing).length;
    const nums=values.map(numericCell).filter(v=>v!==null);
    if(!nums.length||nums.length!==values.length-absent)continue;
    const sorted=[...nums].sort((a,b)=>a-b);
    const quantile=p=>{const i=(sorted.length-1)*p,j=Math.floor(i);return sorted[j]+(sorted[Math.min(j+1,sorted.length-1)]-sorted[j])*(i-j);};
    const mean=nums.reduce((s,v)=>s+v/nums.length,0);
    const sd=nums.length>1?Math.sqrt(nums.reduce((s,v)=>s+(v-mean)**2/(nums.length-1),0)):null;
    columns.push({index:col,name:names[col],count:nums.length,missing:absent,min:sorted[0],max:sorted.at(-1),mean,median:quantile(.5),q1:quantile(.25),q3:quantile(.75),sd,sum:nums.reduce((s,v)=>s+v,0)});
  }
  // Sample only the chart; calculations use every extracted row.
  const selected=columns.slice(0,12);
  const labelIndex=names.findIndex((_,i)=>!columns.some(c=>c.index===i));
  const step=Math.max(1,Math.ceil(data.length/100));
  const points=[];
  for(let i=0;i<data.length;i+=step)points.push({label:labelIndex<0?'Row '+(i+1):String(data[i][labelIndex]??'Row '+(i+1)).slice(0,80),values:selected.map(c=>numericCell(data[i][c.index]))});
  return {rowCount:data.length,columnCount:names.length,columns:columns.slice(0,20),numericCount:columns.length,series:selected.map(c=>c.name),points,sampled:step>1};
}
