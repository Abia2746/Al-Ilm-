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
