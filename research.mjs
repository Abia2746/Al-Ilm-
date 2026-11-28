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
