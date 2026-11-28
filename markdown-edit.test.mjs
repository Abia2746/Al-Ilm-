import test from 'node:test';
import assert from 'node:assert/strict';
import {markdownAppendRequest,appendMarkdownSection} from './research.mjs';
const files=[{path:'README.md',size:5000},{path:'docs/README.md',size:100}];
test('named Markdown section request selects the exact file',()=>{
 const request='Edit my repository. Improve the README.md file by adding a short, professional section titled "Engineering Principles", explaining accurate reasoning.';
 assert.deepEqual(markdownAppendRequest(files,request),{path:'README.md',heading:'Engineering Principles',literal:null});
 assert.equal(markdownAppendRequest(files,'Edit README.md and docs/README.md by adding a section titled "Test"'),null);
});
test('exact supplied section content requires no model',()=>{
 const request='Add a section titled "Engineering Principles" to README.md.\nSection content (exact):\nVerify every proposed change.';
 const op=markdownAppendRequest(files,request);
 assert.equal(op.literal,'Verify every proposed change.');
 const original='# Existing README\n\nDo not change this.\n';
 const revised=appendMarkdownSection(original,op.heading,op.literal);
 assert.ok(revised.startsWith(original));
 assert.equal(revised,original+'\n## Engineering Principles\n\nVerify every proposed change.\n');
 assert.throws(()=>appendMarkdownSection(revised,op.heading,'Duplicate'));
 assert.throws(()=>appendMarkdownSection(original,op.heading,'# Unexpected heading'));
 assert.throws(()=>appendMarkdownSection(original,op.heading,''));
});
