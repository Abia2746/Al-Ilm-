import test from 'node:test';
import assert from 'node:assert/strict';
import {personalMemory,preferenceCandidate,memoryAllowed,upsertMemory,retrievePersonalMemory} from './workspace-data.mjs';
test('memory defaults to off and disabled storage does not retrieve',()=>{
 assert.deepEqual(personalMemory(),{enabled:false,auto:false,items:[]});
 assert.deepEqual(retrievePersonalMemory({enabled:false,items:[]},'question',()=>{throw Error('unexpected retrieval');}),[]);
});
test('automatic candidates limited to explicit response preferences',()=>{
 assert.equal(preferenceCandidate('I prefer detailed answers').key,'answer-length');
 assert.equal(preferenceCandidate('I prefer concise answers').key,'answer-length');
 assert.equal(preferenceCandidate('I like football'),null);
 assert.equal(preferenceCandidate('I have a medical diagnosis'),null);
 assert.equal(preferenceCandidate('Preferred response style: detailed.').key,'answer-length');
 assert.equal(memoryAllowed('My password is example'),false);
 assert.equal(memoryAllowed('My email is name@example.org'),false);
});
test('contradictory response preferences replace category and do not mutate prior state',()=>{
 const a=upsertMemory({enabled:true,auto:true,items:[]},preferenceCandidate('I prefer detailed answers'),1,()=> 'id1');
 const b=upsertMemory(a,preferenceCandidate('I prefer concise answers'),2,()=> 'id2');
 assert.equal(b.items.length,1);
 assert.equal(b.items[0].id,'id1');
 assert.match(b.items[0].text,/concise/);
 assert.match(a.items[0].text,/detailed/);
 assert.equal(b.items[0].updated,2);
});
test('manual entries retrieved only by relevance with a three-entry budget',()=>{
 let a={enabled:true,auto:true,items:[]};
 a=upsertMemory(a,preferenceCandidate('I prefer detailed answers'),1,()=> 'pref');
 a=upsertMemory(a,{text:'Project is a research app'},2,()=> 'project');
 a=upsertMemory(a,{text:'Favourite subject is history'},3,()=> 'subject');
 const hits=retrievePersonalMemory(a,'research app',(_query,sources)=>sources.filter(s=>s.text.includes('research')));
 assert.deepEqual(hits.map(x=>x.id),['pref','project']);
});
