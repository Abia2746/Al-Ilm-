import test from 'node:test';
import assert from 'node:assert/strict';
import { indexPaper, evidence, review, classify } from './academic.mjs';
import { validateResponse } from './engine.mjs';
test('extracts multi-line questions, joins unique subparts and preserves marks', () => {
  const rows = indexPaper(
    '01.1 Explain memory.\nUse evidence. [4 marks]\n01.2 Discuss childhood. [6 marks]',
    '1.2 Credit examples\n01.1 Credit theory',
  );
  assert.deepEqual(
    rows.map((q) => [q.topic, q.marks, q.scheme]),
    [
      ['Memory', 4, 'Credit theory'],
      ['Families and households', 6, 'Credit examples'],
    ],
  );
});
test('ambiguous or missing scheme entries stay unmatched', () => {
  assert.equal(indexPaper('01 Explain.', '01 A\n01 B')[0].scheme, null);
  assert.equal(indexPaper('01 Explain.', '02 A')[0].scheme, null);
  assert.ok(indexPaper('1 A\n01 B', '1 C').every((q) => q.scheme === null));
});
test('abstains on tied and unknown topics', () => {
  assert.equal(classify('x y', { a: ['x'], b: ['y'] }), 'Review topic');
  assert.throws(() => indexPaper('Title', ''));
});
test('citation text and line trace to the source', () => {
  const s = { title: 'Notes', text: 'First line\nMemory needs rehearsal.' };
  assert.deepEqual(evidence('memory', [s]), [
    { title: 'Notes', line: 2, quote: s.text.split('\n')[1], score: 1 },
  ]);
  assert.deepEqual(evidence('unrelated', [s]), []);
});
test('recall intervals incorporate failures', () => {
  const c = review({ known: 0, missed: 0 }, true, 0);
  assert.equal(review(c, true, 0).due, 172800000);
  assert.equal(review(c, false, 0).due, 600000);
});
test('rejects untrusted response shapes', () =>
  assert.throws(() => validateResponse({ blocks: [{ type: 'html', text: 'unsafe' }] })));
import { checkFindings } from './academic.mjs';
import { summarizeCSV } from './analysis-worker.mjs';
test('research requires exact quotations associated with the referenced source', () => {
  const hits = [{ quote: 'First source text.', line: 4, title: 'Notes' }];
  const checked = checkFindings(
    JSON.stringify({ findings: [{ claim: 'Interpretation', source: 1, quote: 'source text' }] }),
    hits,
  );
  assert.equal(checked[0].line, 4);
  for (const f of [
    { source: 2, quote: 'source text' },
    { source: 1, quote: 'invented' },
    { source: 1, quote: '' },
  ])
    assert.throws(() =>
      checkFindings(JSON.stringify({ findings: [{ claim: 'Claim', ...f }] }), hits),
    );
});
test('CSV recognises quoted commas, escaped quotes, CRLF, missing values and numeric means', () => {
  const result = summarizeCSV('Label,Score\r\n"a,""b""",3\r\nc,5\r\nd,\r\n');
  assert.deepEqual(result, [
    ['Label', '3', '—', '—', '—'],
    ['Score', '2', '3', '5', '4'],
  ]);
  assert.throws(() => summarizeCSV('a,b\nx'));
  assert.throws(() => summarizeCSV('a\n"unterminated'));
});
import { markdownParts } from './markdown.mjs';
test('Markdown keeps code fences literal and separates lists and headings', () => {
  assert.deepEqual(markdownParts('# Title\n- Item\n```html\n<b>x</b>\n```'), [
    { tag: 'h3', text: 'Title' },
    { tag: 'li', text: 'Item' },
    { tag: 'pre', text: '<b>x</b>' },
  ]);
});
import { fresh, loadWorkspace, storageKey, calendarEvent } from './workspace-data.mjs';
const storage = (items) => ({ getItem: (key) => items[key] ?? null });
test('legacy memory and review history survive upgrade, edit, switch and reload', () => {
  const original = { notes: ['Keep'], cards: [{ q: 'Q', a: 'A', known: 4, missed: 1 }] };
  const w = loadWorkspace(storage({ 'alilm-v1': JSON.stringify(original) }));
  assert.equal(w.projects[0].cards[0].known, 4);
  w.projects[0].notes[0] = 'Edited';
  w.projects.push(fresh('Second'));
  w.selected = 1;
  const next = loadWorkspace(storage({ [storageKey]: JSON.stringify(w) }));
  assert.deepEqual(next.projects[1].notes, []);
  assert.deepEqual(next.projects[0].notes, ['Edited']);
  next.projects[0].notes.splice(0, 1);
  assert.deepEqual(
    loadWorkspace(storage({ [storageKey]: JSON.stringify(next) })).projects[0].notes,
    [],
  );
});
test('invalid project selection fails explicitly', () =>
  assert.throws(() => loadWorkspace(storage({ [storageKey]: '{"selected":9,"projects":[]}' }))));
test('calendar export uses UTC, unique ID, alarm and escaped user text', () => {
  const s = calendarEvent({ id: 'test', time: 0, name: 'Revise, then\nreview' }, 0);
  assert.ok(s.includes('DTSTART:19700101T000000Z\r\n'));
  assert.ok(s.includes('SUMMARY:Revise\\, then\\nreview\r\n'));
  assert.ok(s.includes('BEGIN:VALARM'));
});
import { searchWikipedia } from './research.mjs';
import { readingSession, inertDocument } from './computer.mjs';
test('public search sends only explicit terms and retains a revision citation', async () => {
  const result = await searchWikipedia('recall', async (url, options) => {
    assert.equal(new URL(url).searchParams.get('gsrsearch'), 'recall');
    assert.equal(options.credentials, 'omit');
    return {
      ok: true,
      json: async () => ({
        query: { pages: [{ title: 'Memory', index: 1, lastrevid: 123, extract: 'Source text.' }] },
      }),
    };
  });
  assert.equal(result[0].url, 'https://en.wikipedia.org/w/index.php?oldid=123');
});
test('reading session scope denies ungranted operations, inert text remains escaped', () => {
  const details = { open: false },
    doc = { body: {}, querySelectorAll: () => [details] };
  const run = readingSession({ contentDocument: doc }, ['Expand answers']);
  run('Expand answers');
  assert.equal(details.open, true);
  assert.throws(() => run('Read headings'));
  assert.throws(() => run('Next screen'));
  assert.ok(inertDocument('# Hi\nQ || <img src=x>').includes('&lt;img src=x&gt;'));
});
test('reads spaced AQA box identifiers and identifiers on their own line', () => {
  const result = indexPaper(
    '0 1 . 2\nExplain duty of care. [4 marks]\n02\nDiscuss negligence. [6 marks]',
    '01.2 Credit foreseeability.\n2 Credit duty.',
  );
  assert.deepEqual(
    result.map((r) => [r.id, r.marks, r.scheme]),
    [
      ['01.2', 4, 'Credit foreseeability.'],
      ['02', 6, 'Credit duty.'],
    ],
  );
});
import { validateApp } from './builder.mjs';
test('app spec accepts known components and rejects unrecognised executable shapes', () => {
  const s = {
    title: 'Revision',
    sections: [{ kind: 'recall', title: 'Memory', items: [{ label: 'Q', detail: 'A' }] }],
  };
  assert.deepEqual(validateApp(s), s);
  s.sections[0].kind = 'script';
  assert.throws(() => validateApp(s));
});
test('page boundary keeps paper and scheme locations distinct', () => {
  const q = indexPaper(
    '01 Explain memory. [4 marks]\f02 Evaluate negligence. [6 marks]',
    '02 Duty.\f01 Retrieval.',
  );
  assert.deepEqual(
    q.map((r) => [r.page, r.schemePage]),
    [
      [1, 2],
      [2, 1],
    ],
  );
});
test('Markdown table parser retains literal cell contents', () => {
  assert.deepEqual(markdownParts('| Topic | Marks |\n|---|---:|\n| Memory | 4 |'), [
    { tag: 'table', headers: ['Topic', 'Marks'], rows: [['Memory', '4']] },
  ]);
});
import { completeTask } from './workspace-data.mjs';
test('recurring tasks advance to the next due day without duplicating missed occurrences', () => {
  const d = new Date(2026, 10, 1, 16).getTime(),
    now = new Date(2026, 10, 4, 18).getTime();
  const t = completeTask({ id: 'a', name: 'Review', time: d, repeat: 'Daily', alerted: true }, now);
  assert.equal(t.time, new Date(2026, 10, 5, 16).getTime());
  assert.equal(t.alerted, false);
  assert.equal(t.done, false);
  assert.match(calendarEvent(t), /RRULE:FREQ=DAILY/);
  assert.equal(completeTask({ done: false }).done, true);
});
import { reviewQueue } from './academic.mjs';
test('study coach ranks missed and overdue cards while respecting future due dates', () => {
  const now = 20 * 86400000;
  const a = { q: 'steady', known: 8, missed: 1, due: now },
    b = { q: 'weak', known: 1, missed: 6, due: now - 1000 },
    c = { q: 'wait', due: now + 10 };
  assert.deepEqual(reviewQueue([a, c, b], now), [b, a]);
});
import { analyseCSV } from './analysis-worker.mjs';
test('histograms include endpoints, exclude missing values and conserve counts', () => {
  const result = analyseCSV('n,k\n1,abc\n2,def\n2,ghi\n3,jkl');
  const d = result.distributions[0];
  assert.equal(d.name, 'n');
  assert.equal(result.distributions.length, 1);
  assert.deepEqual(
    d.bins.map((b) => b.count),
    [1, 3],
  );
  assert.equal(d.bins[1].high, 3);
  assert.equal(analyseCSV('x\n5\n5').distributions[0].bins[0].count, 2);
});
import { restoreProjects } from './workspace-data.mjs';
test('restores current and legacy projects and rejects hostile source links', () => {
  const p = fresh('Revision');
  p.notes.push('A note');
  const raw = () => JSON.stringify({ selected: 0, projects: [p] });
  assert.deepEqual(restoreProjects(raw(), validateResponse)[0].notes, p.notes);
  assert.deepEqual(restoreProjects('{"notes":["old"],"cards":[]}', validateResponse)[0].notes, [
    'old',
  ]);
  p.sources.push({ title: 'Test', text: 'x', url: 'javascript:alert(1)' });
  assert.throws(() => restoreProjects(raw(), validateResponse));
});
import { verifyDOI } from './research.mjs';
test('DOI verification checks the registered identifier and compares the supplied title', async () => {
  const get = async () => ({
    ok: true,
    json: async () => ({
      message: {
        DOI: '10.1234/example',
        title: ['Study Design'],
        author: [{ given: 'A', family: 'Smith' }],
      },
    }),
  });
  const out = await verifyDOI('https://doi.org/10.1234/example', 'Study design!', get);
  assert.equal(out.match, true);
  assert.equal(out.authors, 'A Smith');
  assert.equal((await verifyDOI('10.1234/example', 'Other title', get)).match, false);
  await assert.rejects(() => verifyDOI('10.1234/wrong', '', get));
});
test('separates numbered questions from headers and number-led continuation text', () => {
  const p =
    '9.00 Exam 1\n  1. First question?\n     50 states are mentioned.\f9.00 Exam 1\n  2. Second question?';
  const rows = indexPaper(p, '');
  assert.deepEqual(
    rows.map((r) => r.id),
    ['1', '2'],
  );
  assert.match(rows[0].text, /50 states/);
});
test('uses extracted colour only for the matching question stem and option', () => {
  const q = '1. Which colour is darkest?\nA) White\nB) Black\nC) Pink';
  assert.equal(indexPaper(q, q)[0].scheme, null);
  const keys = [{ page: 1, id: '1', option: 'B' }];
  assert.equal(indexPaper(q, q, {}, keys)[0].scheme, 'Correct option: B');
  assert.equal(indexPaper(q, q.replace('darkest', 'lightest'), {}, keys)[0].scheme, null);
  assert.equal(indexPaper(q, q, {}, [...keys, ...keys])[0].scheme, null);
});

import { practiceSelection, practiceDocument } from './academic.mjs';
test('practice packs combine facets, retain origin and separate scheme text from questions', () => {
  const row = {
    id: '01',
    topic: 'Memory',
    text: 'Explain recall.',
    scheme: 'Accept retrieval.',
    page: 2,
    schemePage: 5,
    marks: 4,
  };
  const papers = [
    {
      title: 'Paper A',
      year: '2025',
      rows: [row, { ...row, id: '02', marks: 14, draft: 'My response' }],
    },
    { title: 'Paper B', year: '2024', rows: [{ ...row, scheme: null }] },
  ];
  const rows = practiceSelection(papers, {
    year: '2025',
    marks: '4',
    topic: 'Memory',
    attempt: 'Unanswered',
    search: 'recall paper',
  });
  assert.equal(rows.length, 1);
  assert.equal(practiceSelection(papers, { attempt: 'Answered' }).length, 1);
  assert.match(practiceDocument(rows), /Paper A · 2025 · Q01 · Paper p. 2/);
  assert.doesNotMatch(practiceDocument(rows), /Accept retrieval/);
  assert.match(practiceDocument(rows, true), /Scheme p. 5\n\nAccept retrieval/);
  assert.match(
    practiceDocument(practiceSelection(papers, { year: '2024' }), true),
    /No unique matching/,
  );
  assert.throws(() => practiceDocument([]));
});

test('passage ranking ignores question words and substrings, deduplicates repeated evidence and preserves original line references', () => {
  const quote = 'Interference disrupts retrieval from memory.';
  const sources = [
    {
      title: 'Notes',
      text: [
        'The lawn is wet.',
        'Memory.',
        quote,
        quote,
        'Memory and law.',
        'Memory formation.',
      ].join('\n'),
    },
  ];
  const hits = evidence('How does interference disrupt memory?', sources);
  assert.equal(hits[0].quote, quote);
  assert.equal(hits[0].line, 3);
  assert.equal(hits.filter((hit) => hit.quote === quote).length, 1);
  assert.deepEqual(evidence('the and how', sources), []);
  assert.deepEqual(
    evidence('law', sources).map((hit) => hit.line),
    [5],
  );
});
test('CSV profiles report missing entries and linearly interpolated quartiles', () => {
  const r = analyseCSV('x,label\n-2,a\n0,b\n4,\n6,d\n,');
  assert.deepEqual(r.profiles, [
    { name: 'x', missing: 1, median: 2, q1: -0.5, q3: 4.5 },
    { name: 'label', missing: 2, median: null, q1: null, q3: null },
  ]);
  assert.equal(r.rows[1][1], '3');
  assert.equal(analyseCSV('n\n6').profiles[0].median, 6);
});

import { mathTree } from './markdown.mjs';
test('native math supports fractions, roots and both scripts, and declines unsupported syntax', () => {
  const m = mathTree(String.raw`\frac{x_i^2}{\sqrt{4}}`);
  assert.equal(m[1][0], 'mfrac');
  assert.equal(m[1][1][1][0], 'msubsup');
  assert.equal(m[1][2][1][0], 'msqrt');
  for (const invalid of [
    '{x',
    'x^',
    'x^2^3',
    String.raw`\href{bad}`,
    '{'.repeat(400) + 'x' + '}'.repeat(400),
  ])
    assert.equal(mathTree(invalid), null);
});

import { searchScholarly } from './research.mjs';
test('scholarly discovery imports DOI-linked abstract text and round-trips in a backup', async () => {
  let address;
  const sources = await searchScholarly('retrieval', async (url, options) => {
    address = url;
    assert.equal(options.credentials, 'omit');
    return {
      ok: true,
      json: async () => ({
        message: {
          items: [
            {
              DOI: '10.1234/abc',
              title: ['Study'],
              abstract: '<jats:p>Memory &amp; recall.</jats:p><jats:p>Second paragraph.</jats:p>',
            },
            { DOI: 'https://fake', title: ['Invalid'], abstract: 'Bad' },
          ],
        },
      }),
    };
  });
  assert.equal(new URL(address).searchParams.get('query.bibliographic'), 'retrieval');
  assert.equal(sources.length, 1);
  assert.equal(sources[0].text, 'Memory & recall.\nSecond paragraph.');
  const p = fresh('Test');
  p.sources = sources;
  assert.equal(
    restoreProjects(JSON.stringify({ projects: [p], selected: 0 }), validateResponse)[0].sources[0]
      .url,
    'https://doi.org/10.1234/abc',
  );
});

import { researchBrief, briefText } from './research.mjs';
test('research brief keeps source provenance and discloses partial provider failure', async () => {
  const source = {
    title: 'Study',
    url: 'https://doi.org/10.1234/test',
    text: 'Introduction\nMemory shapes recall.',
  };
  const report = await researchBrief(
    'How does recall work?',
    [
      { name: 'Registry', search: async () => [source, source] },
      {
        name: 'Other',
        search: async () => {
          throw Error('offline');
        },
      },
    ],
    evidence,
  );
  assert.equal(report.discovered, 1);
  assert.deepEqual(report.failed, ['Other']);
  assert.equal(report.hits[0].line, 2);
  const reportText = briefText(report, [{ ...report.hits[0], claim: 'Interpretation' }]);
  for (const txt of [
    'Unavailable providers: Other',
    'Interpretation [1]',
    source.url,
    'Memory shapes recall.',
  ])
    assert.ok(reportText.includes(txt));
});
import { keyedOptions } from './academic.mjs';
test('multiple-choice practice accepts a single explicit key and unique contiguous option labels', () => {
  const row = { text: 'Choose the answer.\nA) First\nB) Second', scheme: 'Correct option: B' };
  assert.deepEqual(keyedOptions(row), { key: 'B', letters: ['A', 'B'] });
  for (const invalid of [
    { scheme: 'Credit relevant discussion.' },
    { scheme: 'Correct option: C' },
    { text: row.text + '\nB) Duplicate' },
    { text: 'No options' },
  ])
    assert.equal(keyedOptions({ ...row, ...invalid }), null);
});

test('project backups retain editable pages, restored versions, skill selection and prior source context', () => {
  const p = fresh('Study');
  p.pages = [
    { title: 'Plan', body: 'New text', history: [{ title: 'Plan', body: 'Earlier text' }] },
  ];
  p.skills = [{ name: 'Question coach', instructions: 'Ask one short question.' }];
  p.activeSkill = 'Question coach';
  p.chat = [
    {
      role: 'user',
      content: 'My question',
      excerpt: 'Source material',
      memoryHits: [{ title: 'Prior chat', quote: 'Recall material' }],
    },
  ];
  const restore = () =>
    restoreProjects(JSON.stringify({ projects: [p], selected: 0 }), validateResponse)[0];
  assert.deepEqual(restore().pages, p.pages);
  assert.deepEqual(restore().chat, p.chat);
  assert.equal(restore().activeSkill, 'Question coach');
  p.skills.push({ ...p.skills[0] });
  assert.throws(restore);
  p.skills.pop();
  p.pages[0].history = [{ body: 'Missing title' }];
  assert.throws(restore);
});
