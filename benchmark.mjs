import { performance } from 'node:perf_hooks';
import { indexPaper } from './academic.mjs';
// Authored regression fixtures, including terminology outside the initial taxonomy.
const set = [
  ['Explain retrieval failure', 'Memory'],
  ['Discuss the working memory model', 'Memory'],
  ['Evaluate the multi-store model', 'Memory'],
  ['Explain self-disclosure', 'Relationships'],
  ['Evaluate filter theory', 'Relationships'],
  ['Explain parasocial interaction', 'Relationships'],
  ['Explain maternal deprivation', 'Attachment'],
  ['Discuss attachment', 'Attachment'],
  ['Explain how childhood changes', 'Families and households'],
  ['Discuss conjugal roles', 'Families and households'],
  ['Evaluate labelling', 'Crime and deviance'],
  ['Explain a duty of care', 'Tort'],
  ['Explain negligence', 'Tort'],
  ['Explain mens rea', 'Criminal law'],
  ['Explain the insanity defence', 'Criminal law'],
  ['Discuss social class in schools', 'Education'],
];
const paper = set.map(([q], i) => i + 1 + '. ' + q + ' [4 marks]').join('\n');
const scheme = set
  .map((_, i) => i + 1 + '. Criterion ' + (i + 1))
  .reverse()
  .join('\n');
const timings = [];
let out;
for (let i = 0; i < 101; i++) {
  const t = performance.now();
  out = indexPaper(paper, scheme);
  if (i) timings.push(performance.now() - t);
}
timings.sort((a, b) => a - b);
console.log(
  JSON.stringify(
    {
      items: set.length,
      extracted: out.length,
      correctTopic: out.filter((r, i) => r.topic === set[i][1]).length,
      review: out.filter((r) => r.topic === 'Review topic').length,
      matched: out.filter((r, i) => r.scheme === 'Criterion ' + (i + 1)).length,
      correctMarks: out.filter((r) => r.marks === 4).length,
      median_ms: timings[49],
      p95_ms: timings[94],
    },
    null,
    2,
  ),
);
