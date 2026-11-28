import test from 'node:test';
import assert from 'node:assert/strict';
import {documentPassages,evidence} from './academic.mjs';
test('PDF excerpt identifies the original page offset',()=>{
 const item=documentPassages({kind:'pdf',first:4,text:'Opening introduction\fRelevant evidence about synaptic transmission'},'synaptic transmission',evidence);
 assert.equal(item.location,'Page 5');
 assert.equal(item.matched,true);
});
test('PowerPoint and Excel preserve structural labels',()=>{
 assert.equal(documentPassages({kind:'pptx',text:'Slide 1\nWelcome\nSlide 2\nResearch findings'},'findings',evidence).location,'Slide 2');
 assert.equal(documentPassages({kind:'xlsx',text:'Sheet: Income\n100\t200\nSheet: Costs\nFees\t20'},'fees',evidence).location,'Sheet: Costs');
});
test('no match is explicitly marked as a fallback',()=>{
 const item=documentPassages({kind:'txt',text:'Opening reference text'},'unknown keyword',evidence);
 assert.equal(item.matched,false);assert.equal(item.quote,'Opening reference text');
});
test('long source passages are bounded and literal',()=>{
 const item=documentPassages({kind:'docx',text:'Evidence '+ 'x'.repeat(3000)},'Evidence',evidence,200);
 assert.ok(item.quote.length<=200);assert.match(item.quote,/Evidence/);
});
