import test from 'node:test';
import assert from 'node:assert/strict';
import {researchPlan,deepResearchIntent,runDeepResearch,selectChatTools} from './research.mjs';
const hit=(url,quote,score=1)=>({url,quote,score,title:url,provider:'Fixture'});
test('explicit deep research uses bounded public queries',()=>{
 assert.equal(deepResearchIntent('Conduct deep research on AI governance'),true);
 assert.equal(selectChatTools('Conduct deep research on AI governance').kind,'deep');
 assert.notEqual(selectChatTools("Don't search the web; conduct deep research on AI governance").kind,'deep');
 assert.deepEqual(researchPlan('Conduct deep research on AI governance'),['AI governance','AI governance evidence findings']);
});
test('deduplicates sources, retains evidence and prefers distinct domains',async()=>{
 const report=await runDeepResearch({queries:['first','second','ignored'],search:async()=>({hits:[hit('https://example.org/a','original',3),hit('https://example.org/b','second',2),hit('https://other.example/c','third')],failed:['Offline provider']}),rank:()=>[]});
 assert.deepEqual(report.queries,['first','second']);
 assert.equal(report.sources.length,3);
 assert.equal(report.sources[1].url,'https://other.example/c');
 assert.equal(report.failures.length,2);
});
test('opens only approved bounded sources and retains failures',async()=>{
 const root='https://example.org/a';
 let readCalls=0;
 const report=await runDeepResearch({queries:['topic'],roots:[root],search:async()=>({hits:[hit(root,'snippet'),hit('https://other.example/b','fallback')],failed:[]}),read:async url=>{readCalls++;if(url!==root)throw Error('blocked');return {url,title:'Page',kind:'html',text:'Extracted actual page evidence',truncated:false};},rank:()=>[],approveReads:async()=>true});
 assert.equal(readCalls,2);
 assert.deepEqual(report.readURLs,[root]);
 assert.equal(report.sources[0].quote,'Extracted actual page evidence');
 assert.equal(report.sources[0].fullText,true);
 assert.equal(report.sources[1].quote,'fallback');
 assert.equal(report.failures.length,1);
});
test('declined reads perform no website request',async()=>{
 const report=await runDeepResearch({queries:['topic'],roots:['https://example.org/a'],search:async()=>({hits:[],failed:[]}),rank:()=>[],read:async()=>assert.fail('unexpected read'),approveReads:async()=>false});
 assert.equal(report.sources.length,0);
});
test('stop prevents further queries',async()=>{
 const controller=new AbortController();
 let calls=0;
 await assert.rejects(runDeepResearch({queries:['first','second'],search:async()=>{calls++;controller.abort();return {hits:[],failed:[]};},rank:()=>[],signal:controller.signal}),{name:'AbortError'});
 assert.equal(calls,1);
});
