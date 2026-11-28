import test from 'node:test';
import assert from 'node:assert/strict';
import {visualRequest,validateResponse,linearPoints,visualText,flashcardQuizRequest} from './engine.mjs';

test('chart values are preserved, not invented',()=>{
 const b=visualRequest('Create an interactive bar chart: A: 2, B: -3')[0];
 assert.deepEqual(b.points,[{label:'A',value:2},{label:'B',value:-3}]);
 assert.equal(visualRequest('Bar chart: unknown')[0].type,'paragraph');
});
test('linear graph calculations and text export',()=>{
 const b=visualRequest('Show an interactive graph of y = 2x + 3')[0];
 assert.equal(b.m,2);assert.equal(b.c,3);
 assert.equal(linearPoints(b.m,b.c)[10].y,3);
 assert.match(visualText(b),/2x \+ 3/);
});
test('flow and checklist, unrelated questions remain normal chat',()=>{
 assert.deepEqual(visualRequest('Flowchart: Input -> Process -> Output')[0].items,['Input','Process','Output']);
 assert.equal(visualRequest('Interactive checklist: Read; Revise; Practise')[0].items.length,3);
 assert.equal(visualRequest('What is a graph?'),null);
});
test('reject unbounded, invalid and executable visual payloads',()=>{
 for(const block of [{type:'visual',kind:'html',title:'test'},{type:'visual',kind:'linear',title:'test',m:Infinity,c:0},{type:'visual',kind:'bar',title:'test',points:[{label:'a',value:1},{label:'b',value:'1'}]}]){
  assert.throws(()=>validateResponse({blocks:[block]}));
 }
});
test('quiz reference keys come from stored flashcards',()=>{
 const cards=[{q:'1+1?',a:'2'},{q:'1+2?',a:'3'},{q:'2+2?',a:'4'}];
 const b=flashcardQuizRequest('Quiz me on my flashcards',cards)[1];
 b.questions.forEach((q,i)=>assert.equal(q.options[q.correct],cards[i].a));
 assert.equal(flashcardQuizRequest('Quiz me on my flashcards',cards.slice(0,1))[0].type,'recall');
 assert.equal(flashcardQuizRequest('Explain flashcards',cards),null);
});
