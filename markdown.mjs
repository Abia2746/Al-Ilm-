// A deliberately small Markdown grammar. No raw HTML or external resources.
export function markdownParts(text) {
  const parts = [];
  let code = null;
  const lines = text.split(/\r?\n/),
    cells = (line) =>
      line
        .trim()
        .replace(/^\||\|$/g, '')
        .split('|')
        .map((s) => s.trim());
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (/^\s*```/.test(line)) {
      if (code === null) code = [];
      else {
        parts.push({ tag: 'pre', text: code.join('\n') });
        code = null;
      }
    } else if (code !== null) code.push(line);
    else if (
      line.includes('|') &&
      lines[i + 1]?.includes('|') &&
      cells(lines[i + 1]).every((cell) => /^:?-{3,}:?$/.test(cell))
    ) {
      const headers = cells(line),
        rows = [];
      i++;
      while (
        i + 1 < lines.length &&
        lines[i + 1].includes('|') &&
        cells(lines[i + 1]).length === headers.length
      )
        rows.push(cells(lines[++i]));
      parts.push({ tag: 'table', headers, rows });
    } else if (/^#{1,3} /.test(line)) parts.push({ tag: 'h3', text: line.replace(/^#{1,3} /, '') });
    else if (/^[-*] /.test(line)) parts.push({ tag: 'li', text: line.slice(2) });
    else if (line) parts.push({ tag: 'p', text: line });
  }
  if (code !== null) parts.push({ tag: 'pre', text: code.join('\n') });
  return parts;
}
// Parse a bounded subset of TeX. Unknown notation stays visible in its original form.
export function mathTree(source) {
  if (!source.trim() || source.length > 800) return null;
  const tokens = source.match(/\\[a-zA-Z]+|\d+(?:\.\d+)?|[^\s]/gu) || [];
  const commands = {
    times: '×',
    div: '÷',
    pm: '±',
    le: '≤',
    ge: '≥',
    ne: '≠',
    approx: '≈',
    cdot: '·',
    pi: 'π',
    theta: 'θ',
    sigma: 'σ',
    mu: 'μ',
    alpha: 'α',
    beta: 'β',
  };
  let at = 0;
  function atom(depth) {
    if (depth > 24) throw Error();
    const t = tokens[at++];
    if (!t) throw Error();
    if (t === '{') {
      const children = sequence(depth + 1);
      if (tokens[at++] !== '}' || !children.length) throw Error();
      return ['mrow', ...children];
    }
    if (t === '\\frac') return ['mfrac', atom(depth + 1), atom(depth + 1)];
    if (t === '\\sqrt') return ['msqrt', atom(depth + 1)];
    const v = t.startsWith('\\') ? commands[t.slice(1)] : t;
    if (!v || typeof v !== 'string') throw Error();
    if (/^\d/.test(v)) return ['mn', v];
    if (/^\p{L}$/u.test(v)) return ['mi', v];
    if (/^[+\-−=*×÷/(),.±≤≥≠≈·<>|!]$/u.test(v)) return ['mo', v];
    throw Error();
  }
  function sequence(depth) {
    const parts = [];
    while (at < tokens.length && tokens[at] !== '}') {
      const base = atom(depth);
      let sub, sup;
      while (tokens[at] === '^' || tokens[at] === '_') {
        if (tokens[at++] === '^') {
          if (sup) throw Error();
          sup = atom(depth + 1);
        } else {
          if (sub) throw Error();
          sub = atom(depth + 1);
        }
      }
      parts.push(
        sub && sup
          ? ['msubsup', base, sub, sup]
          : sup
            ? ['msup', base, sup]
            : sub
              ? ['msub', base, sub]
              : base,
      );
    }
    return parts;
  }
  try {
    const result = sequence(0);
    return at === tokens.length && result.length ? ['math', ...result] : null;
  } catch {
    return null;
  }
}
function mathElement(doc, [tag, ...children]) {
  const element = doc.createElementNS('http://www.w3.org/1998/Math/MathML', tag);
  for (const child of children)
    element.append(typeof child === 'string' ? doc.createTextNode(child) : mathElement(doc, child));
  return element;
}

export function renderMarkdown(parent, text) {
  const d = parent.ownerDocument;
  let list;
  for (const part of markdownParts(text)) {
    const n = d.createElement(part.tag);
    if (part.tag === 'li') {
      if (!list) {
        list = d.createElement('ul');
        parent.append(list);
      }
      list.append(n);
    } else {
      list = null;
      parent.append(n);
    }
    if (part.tag === 'table') {
      const head = n.createTHead().insertRow();
      for (const name of part.headers) {
        const th = d.createElement('th');
        th.textContent = name;
        head.append(th);
      }
      const body = n.createTBody();
      for (const values of part.rows) {
        const row = body.insertRow();
        for (const v of values) row.insertCell().textContent = v;
      }
      continue;
    }
    if (part.tag === 'pre') {
      n.textContent = part.text;
      continue;
    }
    for (const segment of part.text.split(
      /(\*\*[^*]+\*\*|`[^`]+`|\\\(.+?\\\)|\\\[.+?\\\]|\$\$[^$]+\$\$|\$(?!\s)[^$\n]+?(?<!\s)\$(?!\d))/g,
    )) {
      const display =
        (segment.startsWith('$$') && segment.endsWith('$$')) ||
        (segment.startsWith('\\[') && segment.endsWith('\\]'));
      const delimited = segment.startsWith('\\(') && segment.endsWith('\\)');
      const dollars = segment.startsWith('$') && segment.endsWith('$') && segment.length > 2;
      if (display || delimited || dollars) {
        const trim = display || delimited ? 2 : 1;
        const tree = mathTree(segment.slice(trim, -trim));
        if (tree) {
          const math = mathElement(d, tree);
          if (display) math.setAttribute('display', 'block');
          n.append(math);
          continue;
        }
      }
      const tag =
        segment.startsWith('**') && segment.endsWith('**')
          ? 'strong'
          : segment.startsWith('`') && segment.endsWith('`')
            ? 'code'
            : null;
      if (tag) {
        const child = d.createElement(tag);
        child.textContent = tag === 'strong' ? segment.slice(2, -2) : segment.slice(1, -1);
        n.append(child);
      } else n.append(d.createTextNode(segment));
    }
  }
}
