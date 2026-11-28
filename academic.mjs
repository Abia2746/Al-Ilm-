import { topics } from './topics.mjs';
export { topics } from './topics.mjs';
// Question identifiers retain leading zeros and separate subparts.
export function sections(text) {
  const entries = [];
  let current,
    page = 1;
  // AQA boxed digits often emerge from a PDF text layer as "0 1 . 2".
  const normalized = text
    .replace(/\r/g, '')
    .replace(/\f/g, '\n\f\n')
    .replace(/^([ \t]*)(\d)[ \t]+(\d)(?=[ \t.])/gm, '$1$2$3')
    .replace(
      /^([ \t]*(?:Q(?:uestion)?[ \t]+)?(?:0\d|\d{1,2}\s*\.\s*\d{1,2}))[ \t]*\n(?=[A-Za-z])/gim,
      '$1 ',
    );
  const numberedWithStops =
    new Set([...normalized.matchAll(/^\s*(\d{1,3})[.)]\s+[A-Za-z]/gm)].map((m) => m[1])).size >= 2;
  for (const line of normalized.split('\n')) {
    if (line === '\f') {
      page++;
      continue;
    }
    if (/^\s*\d+\.\d+\s+(?:exam|midterm|final)\b/i.test(line) || /^\s*\d+\s*$/.test(line)) continue;
    const match = line.match(
      /^\s*(?:Question\s+|Q\s*)?(\d{1,2}(?:\s*\.\s*\d{1,2}|\s*\([a-z]\))?)(?:[.)](?=\s)|\s*[:–-])?\s+(.+?)\s*$/i,
    );
    if (match && !(numberedWithStops && /^\s*\d+\s+/.test(line)) && !/^marks?\b/i.test(match[2])) {
      current = { page, id: match[1].replace(/\s/g, ''), text: match[2] };
      entries.push(current);
    } else if (current && line.trim()) {
      current.text += '\n' + line.trim();
    }
  }
  return entries;
}

export function classify(text, taxonomy) {
  const terms = text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  const normalized = ' ' + terms.join(' ') + ' ';
  const scores = Object.entries(taxonomy)
    .map(([topic, words]) => ({
      topic,
      score: words.filter((word) => normalized.includes(' ' + word.toLowerCase().trim() + ' '))
        .length,
    }))
    .sort((a, b) => b.score - a.score);
  return scores[0]?.score && scores[0].score !== scores[1]?.score
    ? scores[0].topic
    : 'Review topic';
}

export function indexPaper(paper, scheme, taxonomy = topics, blueChoices = null) {
  const questions = sections(paper);
  const criteria = sections(scheme);
  if (!questions.length) throw Error('No numbered questions found. Check the extracted text.');
  const key = (id) => id.replace(/\d+/g, (n) => String(Number(n))).toLowerCase();
  const group = (rows) => {
    const groups = new Map();
    for (const row of rows) {
      const k = key(row.id);
      if (!groups.has(k)) groups.set(k, []);
      groups.get(k).push(row);
    }
    return groups;
  };
  const stem = (row) =>
    row.text
      .split(/\n|\s+[A-E]\)/)[0]
      .normalize('NFKC')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]/gu, '');
  const answers = group(criteria),
    counts = group(questions);
  return questions.map((q) => {
    const k = key(q.id),
      hits = answers.get(k) || [];
    const unique = counts.get(k).length === 1 && hits.length === 1;
    let candidate = unique ? hits[0] : null;
    if (
      !unique &&
      stem(q).length >= 16 &&
      counts.get(k).filter((r) => stem(r) === stem(q)).length === 1
    ) {
      const exact = hits.filter((r) => stem(r) === stem(q));
      if (exact.length === 1) candidate = exact[0];
    }
    let answer = candidate?.text || null;
    if (blueChoices !== null) {
      const selected = blueChoices.filter(
        (c) => candidate && c.page === candidate.page && key(c.id) === k,
      );
      answer = null;
      if (
        selected.length === 1 &&
        stem(q) === stem(candidate) &&
        /^[A-E]$/.test(selected[0].option)
      ) {
        const letter = selected[0].option;
        if (
          q.text
            .split('\n')
            .some((line) => line.startsWith(letter + ')') || line.startsWith(letter + '.'))
        )
          answer = 'Correct option: ' + letter;
      }
    } else if (
      candidate &&
      /^[A-E][.)]\s/m.test(q.text) &&
      stem(q) === stem(candidate) &&
      /^[A-E][.)]\s/m.test(candidate.text) &&
      !/^(?:correct answer|answer key|correct option)\s*:/im.test(candidate.text)
    ) {
      answer = null;
    }
    const mark = q.text.match(/[[(]\s*(\d{1,2})\s*marks?\s*[\])]/i);
    return {
      ...q,
      topic: classify(q.text, taxonomy),
      marks: mark ? Number(mark[1]) : null,
      schemePage: answer ? candidate.page : null,
      scheme: answer,
    };
  });
}

const queryStopwords = new Set(
  'a an the is are was were be been being of for to and or in on at by with from what which who how do does did can could would should this that these those me please explain describe compare discuss'.split(
    ' ',
  ),
);
function passageTokens(value) {
  return (
    value
      .normalize('NFKC')
      .toLowerCase()
      .match(/[\p{L}\p{N}]+/gu) || []
  );
}
export function evidence(query, sources) {
  const terms = new Set(passageTokens(query).filter((word) => !queryStopwords.has(word)));
  if (!terms.size) return [];
  const frequencies = new Map();
  const candidates = [];
  let count = 0,
    totalLength = 0;
  for (const source of sources) {
    source.text.split(/\r?\n/).forEach((quote, i) => {
      const tokens = passageTokens(quote);
      if (!tokens.length) return;
      count++;
      totalLength += tokens.length;
      const matched = new Map();
      for (const term of tokens)
        if (terms.has(term)) matched.set(term, (matched.get(term) || 0) + 1);
      if (!matched.size) return;
      for (const term of matched.keys()) frequencies.set(term, (frequencies.get(term) || 0) + 1);
      candidates.push({
        matched,
        length: tokens.length,
        hit: {
          title: source.title,
          ...(source.url ? { url: source.url } : {}),
          line: i + 1,
          quote,
          score: matched.size,
        },
      });
    });
  }
  const average = totalLength / count;
  // BM25 on individual lines keeps every retrieved passage addressable in the original.
  for (const item of candidates) {
    item.rank = 0;
    for (const [term, frequency] of item.matched) {
      const docs = frequencies.get(term);
      item.rank +=
        (Math.log1p((count - docs + 0.5) / (docs + 0.5)) * frequency * 2.2) /
        (frequency + 1.2 * (0.25 + (0.75 * item.length) / average));
    }
  }
  const distinct = new Set();
  const results = [];
  for (const { hit } of candidates.sort((a, b) => b.rank - a.rank)) {
    const key = hit.quote.trim().replace(/\s+/g, ' ').toLowerCase();
    if (distinct.has(key)) continue;
    distinct.add(key);
    results.push(hit);
    if (results.length === 8) break;
  }
  return results;
}

export function review(card, recalled, now = Date.now()) {
  const days = recalled ? Math.min(60, Math.max(1, (card.days || 0) * 2)) : 0;
  return {
    ...card,
    known: card.known + Number(recalled),
    missed: card.missed + Number(!recalled),
    days,
    due: now + (days ? days * 86400000 : 600000),
  };
}

export function checkFindings(raw, hits) {
  const parsed = JSON.parse(raw);
  if (!Array.isArray(parsed.findings) || !parsed.findings.length || parsed.findings.length > 12)
    throw Error('No valid cited findings returned.');
  return parsed.findings.map((item) => {
    const hit = hits[item.source - 1];
    if (
      !Number.isInteger(item.source) ||
      !hit ||
      typeof item.claim !== 'string' ||
      !item.claim.trim() ||
      typeof item.quote !== 'string' ||
      !item.quote.trim() ||
      !hit.quote.includes(item.quote)
    )
      throw Error('A finding had an invalid source or quotation. Synthesis withheld.');
    return {
      claim: item.claim,
      title: hit.title,
      line: hit.line,
      quote: item.quote,
      ...(hit.url ? { url: hit.url } : {}),
    };
  });
}

export function reviewQueue(cards, now = Date.now()) {
  return cards
    .filter((c) => !c.due || c.due <= now)
    .map((card, index) => {
      const attempts = (card.known || 0) + (card.missed || 0);
      const missRate = ((card.missed || 0) + 1) / (attempts + 2);
      const overdue = card.due ? Math.max(0, now - card.due) / 86400000 : 0;
      return { card, index, score: missRate + Math.min(0.5, overdue / 20) };
    })
    .sort((a, b) => b.score - a.score || a.index - b.index)
    .map((r) => r.card);
}

export function practiceSelection(
  papers,
  { search = '', topic = '', year = '', marks = '', attempt = '' } = {},
) {
  const words = search.toLowerCase().trim().split(/\s+/).filter(Boolean);
  return papers.flatMap((paper) =>
    paper.rows
      .filter((row) => {
        if ((topic && row.topic !== topic) || (year && String(paper.year) !== year)) return false;
        if (marks && String(row.marks ?? 'Unknown') !== marks) return false;
        const answered = Boolean(row.draft?.trim() || row.quizAttempts > 0);
        if ((attempt === 'Answered' && !answered) || (attempt === 'Unanswered' && answered))
          return false;
        const searchable = [
          paper.title,
          paper.year,
          paper.subject,
          row.topic,
          row.text,
          row.marks == null ? 'Marks unknown' : row.marks + ' marks',
        ]
          .join(' ')
          .toLowerCase();
        return words.every((word) => searchable.includes(word));
      })
      .map((row) => ({ paper, row })),
  );
}

export function practiceDocument(selection, answers = false) {
  if (!selection.length) throw Error('Select at least one matching question.');
  const lines = [answers ? '# Self-mark sheet' : '# Practice paper', ''];
  selection.forEach(({ paper, row }, i) => {
    lines.push(
      '## ' + (i + 1) + '. ' + row.topic,
      [
        paper.title,
        paper.year,
        'Q' + row.id,
        row.page && 'Paper p. ' + row.page,
        row.marks != null && row.marks + ' marks',
      ]
        .filter(Boolean)
        .join(' · '),
      '',
    );
    if (answers) {
      if (row.schemePage) lines.push('Scheme p. ' + row.schemePage, '');
      lines.push(row.scheme || 'No unique matching scheme entry.');
    } else lines.push(row.text);
    lines.push('');
  });
  return lines.join('\n');
}

export function keyedOptions(row) {
  const key = /^Correct option:\s*([A-E])\s*$/i.exec(row.scheme || '')?.[1].toUpperCase();
  if (!key) return null;
  const matches = [...row.text.matchAll(/^\s*([A-E])[.)][ \t]+(.+)/gm)];
  if (
    matches.length < 2 ||
    matches.some((m, i) => m[1] !== String.fromCharCode(65 + i)) ||
    !matches.some((m) => m[1] === key)
  )
    return null;
  return { key, letters: matches.map((m) => m[1]) };
}

export function documentPassages(file, query, rank, max=700) {
  const pages=file.kind==='pdf'?String(file.text).split('\f'):[String(file.text)];
  const candidates=[];
  for(const [i,page] of pages.entries()){
    let section=file.kind==='pdf'?'Page '+((file.first||1)+i):'Text';
    let chunk='';
    const flush=()=>{if(chunk.trim())candidates.push({title:section,text:chunk.trim()});chunk='';};
    for(const line of page.split(/\r?\n/)){
      if(file.kind==='pptx'&&/^Slide \d+$/.test(line.trim())||file.kind==='xlsx'&&/^Sheet: .+/.test(line.trim())){flush();section=line.trim().slice(0,150);continue;}
      for(let offset=0;offset<line.length;offset+=420){
        const piece=line.slice(offset,offset+420);
        if(chunk.length+piece.length+1>520)flush();
        chunk+=(chunk?' ':'')+piece;
      }
    }
    flush();
  }
  if(!candidates.length)return {quote:'',location:'No extracted text',matched:false};
  const hits=rank(query,candidates);
  const selected=hits[0];
  const chosen=selected?{quote:selected.quote,location:selected.title,matched:true}:{quote:candidates[0].text,location:candidates[0].title,matched:false};
  return {...chosen,quote:chosen.quote.slice(0,max)};
}
