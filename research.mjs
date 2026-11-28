export async function searchWikipedia(query, request = fetch) {
  if (typeof query !== 'string' || !query.trim() || query.length > 300)
    throw Error('Enter a search of 1–300 characters.');
  const params = new URLSearchParams({
    action: 'query',
    format: 'json',
    formatversion: '2',
    origin: '*',
    generator: 'search',
    gsrsearch: query,
    gsrnamespace: '0',
    gsrlimit: '4',
    prop: 'extracts|info',
    exintro: '1',
    explaintext: '1',
    exlimit: '4',
  });
  const res = await request('https://en.wikipedia.org/w/api.php?' + params, {
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!res.ok) throw Error('Wikipedia search unavailable.');
  const obj = await res.json();
  if (obj.error) throw Error('Wikipedia could not complete this search.');
  return (obj.query?.pages || [])
    .filter(
      (p) => typeof p.extract === 'string' && p.extract.trim() && Number.isSafeInteger(p.lastrevid),
    )
    .sort((a, b) => a.index - b.index)
    .map((p) => ({
      title: p.title,
      text: p.extract.slice(0, 32000),
      url: 'https://en.wikipedia.org/w/index.php?oldid=' + p.lastrevid,
      at: new Date().toISOString(),
    }));
}

export async function verifyDOI(input, expectedTitle = '', request = fetch) {
  const doi = input
    .trim()
    .replace(/^https?:\/\/(?:dx\.)?doi\.org\//i, '')
    .replace(/^doi:\s*/i, '');
  if (!/^10\.\d{4,9}\/[^\s?#]{1,220}$/i.test(doi)) throw Error('Enter a DOI or doi.org link.');
  const res = await request(
    'https://api.crossref.org/works/' + doi.split('/').map(encodeURIComponent).join('/'),
    {
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      redirect: 'error',
    },
  );
  if (!res.ok)
    throw Error(res.status === 404 ? 'No matching Crossref record.' : 'Crossref is unavailable.');
  const item = (await res.json()).message;
  if (item?.DOI?.toLowerCase() !== doi.toLowerCase() || !item.title?.[0])
    throw Error('Registry response did not match the requested DOI.');
  const title = item.title[0],
    authors = (item.author || [])
      .map((a) => [a.given, a.family].filter(Boolean).join(' ') || a.name)
      .filter(Boolean)
      .join(', ');
  const year = item.published?.['date-parts']?.[0]?.[0];
  const norm = (s) =>
    s
      .normalize('NFKC')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim();
  return {
    title,
    authors,
    year,
    doi: item.DOI,
    url: 'https://doi.org/' + item.DOI,
    match: expectedTitle.trim() ? norm(title) === norm(expectedTitle) : null,
  };
}

function abstractText(value) {
  if (typeof value !== 'string') return '';
  // Crossref abstracts can contain JATS markup. Render the resulting string only as text.
  return value
    .slice(0, 100000)
    .replace(/<\/(?:jats:)?(?:p|title|sec)>/gi, '\n')
    .replace(/<[^>]{1,500}>/g, '')
    .replace(/&(amp|lt|gt|apos|quot|nbsp|#\d+|#x[0-9a-f]+);/gi, (entity, code) => {
      const named = { amp: '&', lt: '<', gt: '>', apos: "'", quot: '"', nbsp: ' ' };
      if (code[0] !== '#') return named[code.toLowerCase()];
      const n = code[1].toLowerCase() === 'x' ? parseInt(code.slice(2), 16) : Number(code.slice(1));
      return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : entity;
    })
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .join('\n')
    .slice(0, 32000);
}
export async function searchScholarly(query, request = fetch) {
  if (typeof query !== 'string' || !query.trim() || query.length > 300)
    throw Error('Enter a search of 1–300 characters.');
  const params = new URLSearchParams({
    'query.bibliographic': query.trim(),
    filter: 'has-abstract:true',
    rows: '4',
    select: 'DOI,title,abstract,published',
  });
  const response = await request('https://api.crossref.org/works?' + params, {
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!response.ok) throw Error('Crossref search is unavailable.');
  const items = (await response.json()).message?.items;
  if (!Array.isArray(items)) throw Error('Crossref returned an unreadable search response.');
  const results = [];
  for (const item of items.slice(0, 4)) {
    if (typeof item?.DOI !== 'string' || !/^10\.\d{4,9}\/[^\s?#\\]{1,220}$/i.test(item.DOI))
      continue;
    const title = abstractText(item.title?.[0]),
      text = abstractText(item.abstract);
    if (!title || !text) continue;
    results.push({
      title,
      text,
      url: 'https://doi.org/' + item.DOI.split('/').map(encodeURIComponent).join('/'),
      at: new Date().toISOString(),
    });
  }
  return results;
}

export async function researchBrief(query, searches, rank) {
  if (!query.trim() || query.length > 300)
    throw Error('Enter a public research question up to 300 characters.');
  const responses = await Promise.allSettled(searches.map((provider) => provider.search(query)));
  const failed = [],
    documents = new Map();
  responses.forEach((response, i) => {
    if (response.status === 'rejected') {
      failed.push(searches[i].name);
      return;
    }
    for (const source of response.value) {
      if (!documents.has(source.url))
        documents.set(source.url, { ...source, provider: searches[i].name });
    }
  });
  const hits = [];
  for (const source of documents.values()) {
    // Long abstracts often arrive as one paragraph. Preserve the exact source span for inspection.
    const found = rank(query, [source])[0];
    if (found) hits.push({ ...found, provider: source.provider });
  }
  hits.sort((a, b) => b.score - a.score);
  return { query, hits, failed, discovered: documents.size };
}

export function briefText(brief, findings = []) {
  const lines = [
    brief.query,
    '',
    brief.discovered + ' sources discovered; ' + brief.hits.length + ' matching passages.',
  ];
  if (brief.failed.length) lines.push('Unavailable providers: ' + brief.failed.join(', '));
  if (findings.length) {
    lines.push('', 'Model interpretations');
    for (const item of findings) {
      const index = brief.hits.findIndex((hit) => hit.url === item.url && hit.line === item.line);
      if (index < 0) throw Error('A finding has no matching source.');
      lines.push('- ' + item.claim + ' [' + (index + 1) + ']');
    }
  }
  lines.push('', 'Source passages');
  brief.hits.forEach((hit, i) =>
    lines.push(
      '',
      i + 1 + '. ' + hit.title + ' · ' + hit.provider + ' · line ' + hit.line,
      hit.url,
      hit.quote,
    ),
  );
  return lines.join('\n');
}
