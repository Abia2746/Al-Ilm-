import test from 'node:test';
import assert from 'node:assert/strict';
import {blanketCodingRefusal, codingRequest, generationBudget} from './device.mjs';
import {markdownParts, codeTokens, codeFilename} from './markdown.mjs';

test('detect programming and relevant followups',()=>{
  assert.equal(codingRequest([{role:'user',content:'Write Python to sort a list'}]),true);
  assert.equal(codingRequest([{role:'assistant',content:'```js\nlet a=1\n```'},{role:'user',content:'Fix it'}]),true);
  assert.equal(codingRequest([{role:'assistant',content:'Here is code'},{role:'user',content:'What is the capital of France?'}]),false);
  assert.equal(codingRequest([{role:'user',content:'What is photosynthesis?'}]),false);
  assert.ok(generationBudget('High',true)>generationBudget('High'));
});
test('recognize boilerplate capability disclaimers without retrying contextual refusals',()=>{
  assert.equal(blanketCodingRefusal("I'm sorry for the confusion, but as an AI, I don't have the ability to code. I'm designed to provide explanations and answer questions about programming concepts, but I don't have the capability to write code."),true);
  assert.equal(blanketCodingRefusal("As an AI, I don't have the ability to code. I'm designed to provide explanations."),true);
  assert.equal(blanketCodingRefusal("I cannot write code for credential theft."),false);
  assert.equal(blanketCodingRefusal("I can't run your code here, but here's an example."),false);
});
test('code preserves language, source and completion status',()=>{
  assert.deepEqual(markdownParts('```python\nprint(1)\n```',true),[{tag:'pre',text:'print(1)',language:'python',closed:true}]);
  assert.deepEqual(markdownParts('```js\nconst x = 1',true),[{tag:'pre',text:'const x = 1',language:'js',closed:false}]);
  assert.deepEqual(markdownParts('```html\n<b>x</b>\n```'),[{tag:'pre',text:'<b>x</b>'}]);
});
test('highlighting is lossless and filenames are safe',()=>{
  const raw='const a = "<script>"; // comment\nreturn 123;';
  const parts=codeTokens(raw,'js');
  assert.equal(parts.map(x=>x.text).join(''),raw);
  assert.ok(parts.some(x=>x.kind==='keyword'));
  assert.ok(parts.some(x=>x.kind==='string'));
  assert.equal(codeFilename('python',2),'snippet-2.py');
  assert.equal(codeFilename('__proto__'),'snippet-1.txt');
});
