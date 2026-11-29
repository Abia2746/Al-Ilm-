import test from 'node:test';
import assert from 'node:assert/strict';
import {selectChatTools} from './research.mjs';
test('route research, local chat, attached text and document drafts',()=>{
 assert.equal(selectChatTools('Research UK law').research,true);
 assert.equal(selectChatTools('Explain photosynthesis').research,false);
 assert.equal(selectChatTools('Analyse this file',true).attachment,true);
 assert.equal(selectChatTools('Create a report about memory').artifact,true);
});
test('explicit memory, unsupported tool, URL and search opt-out',()=>{
 assert.deepEqual(selectChatTools('Remember that I prefer concise answers'),{kind:'memory',value:'I prefer concise answers'});
 assert.equal(selectChatTools('Read https://example.org').kind,'url');
 assert.equal(selectChatTools('Run this code').kind,'unsupported');
 assert.equal(selectChatTools("Don't search the web").research,false);
});
test('capability questions stay in chat while concrete requests keep their tool',()=>{
 assert.deepEqual(selectChatTools('Can you read files, research websites & code?'),{kind:'chat',capabilities:true});
 assert.equal(selectChatTools('Could you actually write code?').capabilities,true);
 assert.equal(selectChatTools('Can you research websites about the weather?').research,true);
 assert.equal(selectChatTools('Can you read files?',true).attachment,true);
 assert.equal(selectChatTools('Can you read https://example.org?').kind,'url');
});
