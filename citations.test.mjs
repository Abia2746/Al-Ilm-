import test from 'node:test';
import assert from 'node:assert/strict';
import {citationParts} from './markdown.mjs';
import {validateResponse} from './engine.mjs';
test('only matching canonical source numbers become active references',()=>{
 const text='Claim [1], comparison [2], unsupported [9], ambiguous [01].';
 const parts=citationParts(text,[1,2]);
 assert.equal(parts.map(p=>p.text).join(''),text);
 assert.deepEqual(parts.filter(p=>p.id!==undefined).map(p=>p.known),[true,true,false,false]);
});
test('Markdown link label is not mistaken for an evidence reference',()=>{
 assert.equal(citationParts('[1](https://example.org)',[1]).some(p=>p.id!==undefined),false);
});
test('ordinary paragraphs remain ordinary and literal evidence flags survive validation',()=>{
 const blocks=[{type:'paragraph',text:'A [1]'},{type:'paragraph',text:'Raw evidence [2]',verbatim:true},{type:'heading',text:'Source [1]',citations:true},{type:'table',headers:['Source'],rows:[['[1]']],citations:true}];
 assert.deepEqual(validateResponse({blocks}),blocks);
});
