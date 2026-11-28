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

// Additional manually labelled prompts, evaluated after the taxonomy expansion.
const transfer = [
  ['Psychology', 'Describe how information passes from one neurone to another.', 'Biopsychology'],
  ['Psychology', 'Evaluate the role of the phonological loop.', 'Memory'],
  ['Psychology', 'What can the strange situation reveal?', 'Attachment'],
  ['Psychology', 'Explain the effect of deindividuation.', 'Aggression'],
  ['Psychology', 'Explain how people resist group pressure.', 'Social influence'],
  [
    'Psychology',
    'Distinguish the independent variable from the dependent variable.',
    'Research methods',
  ],
  ['Sociology', 'Explain how secularisation may affect participation.', 'Beliefs in society'],
  ['Sociology', 'Evaluate marketisation in schools.', 'Education'],
  ['Sociology', 'How might the selection of stories affect public perceptions?', 'The media'],
  ['Sociology', 'Explain relative poverty in contemporary Britain.', 'Work, poverty and welfare'],
  ['Sociology', 'Explain the significance of anomie.', 'Crime and deviance'],
  [
    'Sociology',
    'Evaluate the contribution of social mobility research.',
    'Stratification and differentiation',
  ],
  ['Law', 'Discuss whether a mistake prevented an agreement from forming.', 'Law of contract'],
  ['Law', 'Explain the role of judicial precedent.', 'Nature of law and the English legal system'],
  ['Law', 'Assess liability for vicarious liability in this scenario.', 'Tort'],
  ['Law', 'Explain how intoxication affects liability.', 'Criminal law'],
  ['Law', 'Discuss the claimant’s freedom of expression.', 'Human rights'],
  ['Law', 'Explain the remedies available for misrepresentation.', 'Law of contract'],
];
const { subjects } = await import('./topics.mjs');
const { classify } = await import('./academic.mjs');
let correct = 0,
  unassigned = 0;
for (const [subject, prompt, label] of transfer) {
  const result = classify(prompt, subjects[subject]);
  correct += Number(result === label);
  unassigned += Number(result === 'Review topic');
}
console.log(
  JSON.stringify(
    {
      additional_prompts: transfer.length,
      correct,
      unassigned,
      wrong: transfer.length - correct - unassigned,
    },
    null,
    2,
  ),
);
