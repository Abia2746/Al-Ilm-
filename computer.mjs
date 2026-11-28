// This session can act only on the explicitly opened offline reading pane.
export function readingSession(frame, permissions) {
  const granted = new Set(permissions);
  return (action) => {
    if (!granted.has(action)) throw Error('Permission was not granted for this action.');
    const doc = frame.contentDocument;
    if (!doc?.body) throw Error('Document is unavailable.');
    switch (action) {
      case 'Read headings':
        return (
          [...doc.querySelectorAll('h1,h2,h3,summary')].map((n) => n.textContent).join('\n') ||
          'No headings found.'
        );
      case 'Expand answers':
        for (const n of doc.querySelectorAll('details')) n.open = true;
        return 'Answers expanded.';
      case 'Next screen':
        frame.contentWindow.scrollBy(0, Math.max(100, frame.clientHeight - 40));
        return 'Scrolled one screen.';
      default:
        throw Error('Unknown reading action.');
    }
  };
}

export function inertDocument(text) {
  // Only produce our own document elements. User Markdown never becomes HTML.
  const escape = (s) =>
    s.replace(
      /[&<>"']/g,
      (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
    );
  const lines = text.split(/\r?\n/).map((line) => {
    const s = escape(line);
    if (/^#{1,3} /.test(s)) return '<h2>' + s.replace(/^#{1,3} /, '') + '</h2>';
    if (s.includes(' || ')) {
      const [q, ...a] = s.split(' || ');
      return '<details><summary>' + q + '</summary><p>' + a.join(' || ') + '</p></details>';
    }
    return '<p>' + s + '</p>';
  });
  return (
    '<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'"><style>body{font:18px/1.6 system-ui;padding:1em;color:#173b31;background:#fff}summary{cursor:pointer}</style><body>' +
    lines.join('') +
    '</body>'
  );
}
