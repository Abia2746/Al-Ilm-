import test from 'node:test';
import assert from 'node:assert/strict';
import {indexPaper,evidence,review,classify} from './academic.mjs';
import {validateResponse} from './engine.mjs';
test('extracts multi-line questions, joins unique subparts and preserves marks',()=>{
 const rows=indexPaper('01.1 Explain memory.\nUse evidence. [4 marks]\n01.2 Discuss childhood. [6 marks]','1.2 Credit examples\n01.1 Credit theory');
 assert.deepEqual(rows.map(q=>[q.topic,q.marks,q.scheme]),[['Memory',4,'Credit theory'],['Families and households',6,'Credit examples']]);
});
test('ambiguous or missing scheme entries stay unmatched',()=>{
 assert.equal(indexPaper('01 Explain.','01 A\n01 B')[0].scheme,null);
 assert.equal(indexPaper('01 Explain.','02 A')[0].scheme,null);
 assert.ok(indexPaper('1 A\n01 B','1 C').every(q=>q.scheme===null));
});
test('abstains on tied and unknown topics',()=>{
 assert.equal(classify('x y',{a:['x'],b:['y']}),'Review topic');
 assert.throws(()=>indexPaper('Title',''));
});
test('citation text and line trace to the source',()=>{
 const s={title:'Notes',text:'First line\nMemory needs rehearsal.'};
 assert.deepEqual(evidence('memory',[s]),[{title:'Notes',line:2,quote:s.text.split('\n')[1],score:1}]);
 assert.deepEqual(evidence('unrelated',[s]),[]);
});
test('recall intervals incorporate failures',()=>{
 const c=review({known:0,missed:0},true,0);
 assert.equal(review(c,true,0).due,172800000);
 assert.equal(review(c,false,0).due,600000);
});
test('rejects untrusted response shapes',()=>assert.throws(()=>validateResponse({blocks:[{type:'html',text:'unsafe'}]})));
import {checkFindings} from './academic.mjs';
import {summarizeCSV} from './analysis-worker.mjs';
test('research requires exact quotations associated with the referenced source',()=>{
 const hits=[{quote:'First source text.',line:4,title:'Notes'}];
 const checked=checkFindings(JSON.stringify({findings:[{claim:'Interpretation',source:1,quote:'source text'}]}),hits);
 assert.equal(checked[0].line,4);
 for(const f of [{source:2,quote:'source text'},{source:1,quote:'invented'},{source:1,quote:''}])
   assert.throws(()=>checkFindings(JSON.stringify({findings:[{claim:'Claim',...f}]}),hits));
});
test('CSV recognises quoted commas, escaped quotes, CRLF, missing values and numeric means',()=>{
 const result=summarizeCSV('Label,Score\r\n"a,""b""",3\r\nc,5\r\nd,\r\n');
 assert.deepEqual(result,[['Label','3','—','—','—'],['Score','2','3','5','4']]);
 assert.throws(()=>summarizeCSV('a,b\nx'));
 assert.throws(()=>summarizeCSV('a\n"unterminated'));
});
import {markdownParts} from './markdown.mjs';
test('Markdown keeps code fences literal and separates lists and headings',()=>{
 assert.deepEqual(markdownParts('# Title\n- Item\n```html\n<b>x</b>\n```'),[
 {tag:'h3',text:'Title'},{tag:'li',text:'Item'},{tag:'pre',text:'<b>x</b>'}]);
});
