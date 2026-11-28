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
