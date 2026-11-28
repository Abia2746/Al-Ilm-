import test from 'node:test';
import assert from 'node:assert/strict';
import {writingSelection,writingRevision,snapshotPage} from './workspace-data.mjs';

test('a selected-text revision preserves all surrounding text',()=>{
 const base='Introduction\nOld paragraph.\nConclusion';
 const start=base.indexOf('Old');
 const selection=writingSelection(base,start,start+'Old paragraph.'.length);
 assert.equal(writingRevision(base,selection,'Revised paragraph.'),'Introduction\nRevised paragraph.\nConclusion');
});
test('stale suggestions cannot overwrite subsequent edits',()=>{
 const selection=writingSelection('Original',0,8);
 assert.throws(()=>writingRevision('Edited!',selection,'Replacement'),/document changed/i);
});
test('revision limits are explicit and a short whole document can be selected',()=>{
 assert.equal(writingSelection('Short draft',0,0,'document').original,'Short draft');
 assert.throws(()=>writingSelection('x'.repeat(901),0,0,'document'),/900 characters/);
 assert.throws(()=>writingSelection('abc',1,1),/select/i);
});
test('versions are non-mutating, deduplicated and bounded',()=>{
 const page={title:'Draft',body:'Before revision',history:[]};
 const history=snapshotPage(page,'Before AI revision',100);
 assert.equal(page.history.length,0);
 assert.deepEqual(history,[{title:'Draft',body:'Before revision',reason:'Before AI revision',at:100}]);
 assert.equal(snapshotPage({...page,history},'Duplicate',101).length,1);
 const many=Array.from({length:20},(_,i)=>({title:'T',body:String(i)}));
 const next=snapshotPage({...page,history:many},'Before revision',102);
 assert.equal(next.length,20);
 assert.equal(next[0].body,'1');
});
