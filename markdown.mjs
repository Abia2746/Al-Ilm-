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
    for (const segment of part.text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g)) {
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
