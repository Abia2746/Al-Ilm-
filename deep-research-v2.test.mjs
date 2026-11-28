import test from 'node:test';
import assert from 'node:assert/strict';
import {advancedResearchPlan,searchEuropePMC,researchIdentity,researchDiversity,investigateResearch,checkedResearchClaim} from './research.mjs';

test('plan includes primary sources and limitations',()=>{
 const queries=advancedResearchPlan('Deep research on UK law');
 assert.equal(queries.length,3);
 assert.match(queries[1],/primary evidence/);
 assert.match(queries[2],/limitations/);
});

test('DOI and tracking URL duplicates are recognised',()=>{
 assert.equal(researchIdentity({url:'https://doi.org/10.1234/ABC'}),researchIdentity({url:'https://dx.doi.org/10.1234/abc'}));
 assert.equal(researchIdentity({url:'https://example.org/a?utm_source=test#p'}),researchIdentity({url:'https://example.org/a'}));
});

test('different hostnames preferred and identical long titles deduplicated',()=>{
 const title='Long research study title from the original publication';
 const sources=[{title,url:'https://doi.org/10.1234/a',score:9},{title,url:'https://publisher.example/a',score:8},{title:'Other article',url:'https://doi.org/10.1234/b',score:7},{title:'Third article',url:'https://university.example/b',score:2}];
 const result=researchDiversity(sources);
 assert.equal(result.length,3);
 assert.equal(result[1].url,'https://university.example/b');
});

test('Europe PMC abstracts keep original metadata and reject malformed identifiers',async()=>{
 const docs=await searchEuropePMC('research',async()=>({ok:true,json:async()=>({resultList:{result:[
  {source:'MED',id:'123',title:'Study',abstractText:'<p>Relevant evidence.</p>',pubYear:'2025'},
  {source:'MED',id:'../bad',title:'Bad',abstractText:'Content'}
 ]}})}));
 assert.equal(docs.length,1);
 assert.equal(docs[0].url,'https://europepmc.org/article/MED/123');
 assert.equal(docs[0].text,'Relevant evidence.');
 assert.equal(docs[0].date,'2025');
});

test('investigation expands sparse coverage, reads sources, reports failures and preserves provenance',async()=>{
 const calls=[],events=[];
 const report=await investigateResearch({queries:['topic','primary','limits'],roots:['https://example.org/root'],
  search:async q=>{calls.push(q);return {hits:[{title:'Relevant study',url:'https://example.org/a',quote:'Actual search excerpt',score:3},{title:'Unavailable article',url:'https://other.example/b',quote:'Actual abstract',score:1}],failed:[]};},
  read:async url=>{if(url.includes('other.example'))throw Error('not accessible');return {url,title:url,text:'This page contains evidence about the topic.',links:[]};},
  rank:()=>[],onEvent:x=>events.push(x)});
 assert.equal(calls.length,4);
 assert.equal(report.readURLs.length,2);
 assert.equal(report.attempted,3);
 assert.equal(report.sources.length,3);
 assert.ok(report.failures.some(x=>x.includes('other.example')));
 assert.ok(report.sources.some(x=>x.url.includes('other.example')&&!x.fullText));
 assert.ok(events.some(x=>x.startsWith('Read ')));
 assert.deepEqual(report.sources.map(s=>s.id),[1,2,3]);
});

test('stopped research does not start more searches',async()=>{
 const controller=new AbortController();controller.abort();
 await assert.rejects(investigateResearch({queries:['topic'],search:async()=>{throw Error('must not run');},rank:()=>[],signal:controller.signal}),{name:'AbortError'});
});

test('claims require exact quotation, valid source IDs, and supported numbers',()=>{
 const sources=[{id:1,quote:'The study reports 12 participants in the sample.'}];
 const valid=JSON.stringify({claim:'The study reports 12 participants.',evidence:[{id:1,quote:sources[0].quote}]});
 assert.ok(checkedResearchClaim(valid,sources));
 assert.equal(checkedResearchClaim(valid.replace('12 participants.','14 participants.'),sources),null);
 assert.equal(checkedResearchClaim(valid.replace('"id":1','"id":2'),sources),null);
 assert.equal(checkedResearchClaim(valid.replace('in the sample','in the trial'),sources),null);
});
