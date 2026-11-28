import test from 'node:test';
import assert from 'node:assert/strict';
import {selectChatTools} from './research.mjs';
const cases=[["edit my code","github-edit"],["Can you edit my code?","github-edit"],["Fix workspace.mjs","github-edit"],["Update my GitHub repository","github-edit"],["edit my code https://github.com/Abia2746/Al-Ilm-","github-edit"],["Inspect https://github.com/Abia2746/Al-Ilm-","github"],["Edit my essay","chat"],["Can you code?","chat"],["Do not edit my code","chat"]];
test('explicit source-code editing routes to repository workflow, not proofreading',()=>{for(const [prompt,kind] of cases)assert.equal(selectChatTools(prompt).kind,kind,prompt);});
test('explicit target retained',()=>assert.equal(selectChatTools('Edit my code https://github.com/Abia2746/Al-Ilm-').repo,'Abia2746/Al-Ilm-'));
