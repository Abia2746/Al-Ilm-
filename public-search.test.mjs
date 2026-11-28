import test from 'node:test';
import assert from 'node:assert/strict';
import {publicSearchQuery, validSearchLink, researchBrief} from './research.mjs';

test('normalizes only the explicit search prefix',()=>{
 assert.equal(publicSearchQuery('Research UK apprenticeships'),'UK apprenticeships');
 assert.equal(publicSearchQuery('Look up the latest law updates'),'the latest law updates');
 assert.equal(publicSearchQuery('What is UK law?'),'What is UK law?');
});
test('accepts HTTPS source links, rejects unsafe schemes and credentials',()=>{
 assert.equal(validSearchLink('https://www.gov.uk/example'),true);
 assert.equal(validSearchLink('javascript:alert(1)'),false);
 assert.equal(validSearchLink('https://user:pass@example.org'),false);
 assert.equal(validSearchLink('https://example.org:9999'),false);
 assert.equal(validSearchLink('https://example.org/invalid path'),false);
});
test('keeps real provider snippets when ranking finds no lexical match; reports failures',async()=>{
 const brief=await researchBrief('apprenticeships',[
 {name:'GOV.UK',search:async()=>[{title:'Training',text:'Public training guidance',url:'https://www.gov.uk/example',date:'2026-11-01'}]},
 {name:'Brave',search:async()=>{throw Error('unconfigured');}}
 ],()=>[]);
 assert.equal(brief.hits.length,1);
 assert.equal(brief.hits[0].quote,'Public training guidance');
 assert.equal(brief.hits[0].provider,'GOV.UK');
 assert.deepEqual(brief.failed,['Brave']);
});
