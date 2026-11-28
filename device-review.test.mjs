import test from 'node:test';
import assert from 'node:assert/strict';
import { reviewAnswer } from './device.mjs';

const messages = [{role:'user',content:'Explain a topic'}];
const draft = 'This is a complete initial answer with useful details.';
const signal = () => new AbortController().signal;

test('instant streams only one answer', async () => {
  let calls=0, output='';
  const result=await reviewAnswer({messages, mode:'Instant', signal:signal(),
    generate:async (_,__,emit)=>{calls++;emit('answer');return 'answer';},
    onDelta:delta=>output+=delta});
  assert.equal(calls,1);assert.equal(output,'answer');assert.equal(result.review,'not requested');
});

test('high reviews original context and emits only final', async () => {
  let calls=0, output='', stages=[];
  const result=await reviewAnswer({messages,mode:'High',signal:signal(),
    generate:async input=>{if(++calls===1)return draft;assert.equal(input.at(-2).content,draft);assert.deepEqual(input[0],messages[0]);return 'This is the complete corrected answer with better details.';},
    onDelta:delta=>output+=delta,onStage:stage=>stages.push(stage)});
  assert.equal(calls,2);assert.equal(result.review,'model reviewed');assert.equal(output,result.answer);
  assert.deepEqual(stages,['Drafting','Reviewing draft','Final answer']);
});

test('failed review keeps original', async () => {
  let calls=0;
  const result=await reviewAnswer({messages,mode:'Extra High',signal:signal(),generate:async()=>{if(++calls===2)throw Error('context');return draft;}});
  assert.equal(result.answer,draft);assert.match(result.review,/unavailable/);
});

test('short revision keeps original', async () => {
  let calls=0;
  const result=await reviewAnswer({messages,mode:'High',signal:signal(),generate:async()=>++calls===1?draft:'Yes'});
  assert.equal(result.answer,draft);
});

test('code omission keeps original', async () => {
  let calls=0;
  const code='Example:\n```js\nconsole.log(1)\n```';
  const result=await reviewAnswer({messages,mode:'High',signal:signal(),generate:async()=>++calls===1?code:'A lengthy description but no code whatsoever.'});
  assert.equal(result.answer,code);
});

test('cancelled review publishes no draft', async () => {
  const controller=new AbortController();
  let calls=0, output='';
  await assert.rejects(reviewAnswer({messages,mode:'High',signal:controller.signal,generate:async()=>{if(++calls===2)controller.abort();return draft;},onDelta:delta=>output+=delta}),{name:'AbortError'});
  assert.equal(output,'');
});
