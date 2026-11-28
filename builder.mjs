export function validateApp(obj) {
  const str = (x, limit = 4000) => {
    if (typeof x !== 'string' || !x.trim() || x.length > limit) throw Error('Invalid app text.');
    return x;
  };
  if (!obj || !Array.isArray(obj.sections) || !obj.sections.length || obj.sections.length > 12)
    throw Error('Invalid app sections.');
  return {
    title: str(obj.title, 120),
    sections: obj.sections.map((s) => {
      const title = str(s.title, 160);
      if (!Array.isArray(s.items) || !s.items.length || s.items.length > 30)
        throw Error('Invalid app items.');
      if (!['checklist', 'recall', 'notes'].includes(s.kind))
        throw Error('Unsupported app component.');
      return {
        title,
        kind: s.kind,
        items: s.items.map((item) => ({ label: str(item.label), detail: str(item.detail) })),
      };
    }),
  };
}

export function buildApp(document, raw) {
  const app = validateApp(raw),
    doc = document.implementation.createHTMLDocument(app.title);
  const add = (parent, tag, text) => {
    const n = doc.createElement(tag);
    if (text !== undefined) n.textContent = text;
    parent.append(n);
    return n;
  };
  const meta = add(doc.head, 'meta');
  meta.name = 'viewport';
  meta.content = 'width=device-width,initial-scale=1';
  const policy = add(doc.head, 'meta');
  policy.httpEquiv = 'Content-Security-Policy';
  policy.content = "default-src 'none'; style-src 'unsafe-inline'";
  add(
    doc.head,
    'style',
    'body{max-width:46rem;margin:2rem auto;padding:1rem;background:#fbfaf7;color:#173b30;font:18px/1.6 system-ui}h1,h2{font-family:Georgia,serif}section{background:white;border:1px solid #cad8ce;border-radius:16px;padding:1.2rem;margin:1rem 0}label,summary{display:block;padding:.6rem;cursor:pointer}input{margin-right:.7rem}',
  );
  add(doc.body, 'h1', app.title);
  for (const s of app.sections) {
    const section = add(doc.body, 'section');
    add(section, 'h2', s.title);
    for (const item of s.items) {
      if (s.kind === 'recall') {
        const d = add(section, 'details');
        add(d, 'summary', item.label);
        add(d, 'p', item.detail);
      }
      if (s.kind === 'notes') {
        add(section, 'strong', item.label);
        add(section, 'p', item.detail);
      }
      if (s.kind === 'checklist') {
        const label = add(section, 'label');
        add(label, 'input').type = 'checkbox';
        label.append(doc.createTextNode(item.label));
        add(section, 'p', item.detail);
      }
    }
  }
  return '<!doctype html>' + doc.documentElement.outerHTML;
}

export function drawProcess(doc, title, stages) {
  if (
    typeof title !== 'string' ||
    !title.trim() ||
    title.length > 100 ||
    !Array.isArray(stages) ||
    stages.length < 2 ||
    stages.length > 6 ||
    stages.some((s) => typeof s !== 'string' || !s.trim() || s.length > 100)
  )
    throw Error('Use a title and 2–6 stages, up to 100 characters each.');
  const canvas = doc.createElement('canvas'),
    width = 920;
  canvas.width = width;
  const ctx = canvas.getContext('2d');
  if (!ctx) throw Error('Canvas unavailable.');
  function wrap(text, max, font) {
    ctx.font = font;
    const lines = [];
    let line = '';
    for (const word of text.trim().split(/\s+/)) {
      const candidate = line ? line + ' ' + word : word;
      if (ctx.measureText(candidate).width <= max) {
        line = candidate;
        continue;
      }
      if (line) lines.push(line);
      line = '';
      for (const letter of word) {
        if (line && ctx.measureText(line + letter).width > max) {
          lines.push(line);
          line = '';
        }
        line += letter;
      }
    }
    if (line.trim()) lines.push(line.trimEnd());
    return lines;
  }
  const titleFont = 'bold 40px system-ui',
    stageFont = '28px system-ui';
  const heading = wrap(title, 800, titleFont);
  const blocks = stages.map((s) => wrap(s, 740, stageFont));
  const headingHeight = heading.length * 52 + 64;
  canvas.height =
    headingHeight + blocks.reduce((sum, lines) => sum + lines.length * 39 + 74, 0) + 20;
  ctx.fillStyle = '#f9f7ef';
  ctx.fillRect(0, 0, width, canvas.height);
  ctx.textBaseline = 'top';
  ctx.font = titleFont;
  ctx.fillStyle = '#173c33';
  heading.forEach((line, i) => ctx.fillText(line, 60, 32 + i * 52));
  let y = headingHeight;
  blocks.forEach((lines, i) => {
    const h = lines.length * 39 + 30;
    ctx.fillStyle = '#e0ece3';
    ctx.fillRect(56, y, width - 112, h);
    ctx.fillStyle = '#2b644f';
    ctx.fillRect(56, y, 6, h);
    ctx.fillStyle = '#173c33';
    ctx.font = stageFont;
    lines.forEach((line, j) => ctx.fillText(line, 88, y + 15 + j * 39));
    y += h;
    if (i < blocks.length - 1) {
      ctx.strokeStyle = '#527961';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(width / 2, y);
      ctx.lineTo(width / 2, y + 31);
      ctx.lineTo(width / 2 - 6, y + 23);
      ctx.moveTo(width / 2, y + 31);
      ctx.lineTo(width / 2 + 6, y + 23);
      ctx.stroke();
    }
    y += 44;
  });
  canvas.setAttribute('role', 'img');
  canvas.setAttribute('aria-label', [title, ...stages].join('. '));
  canvas.style.maxWidth = '100%';
  canvas.style.height = 'auto';
  return canvas;
}
