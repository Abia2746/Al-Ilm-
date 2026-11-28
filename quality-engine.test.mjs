import test from 'node:test';
import assert from 'node:assert/strict';
import {generationBudget,repetitiveGeneration} from './device.mjs';
test('quality generation budgets increase without changing lightweight defaults',()=>{
 assert.equal(generationBudget('High',true,true),1024);
 assert.equal(generationBudget('High',true,false),640);
});
test('reject the reported repeated-code pattern',()=>{
 const line='session.get_workbook().sheet_properties.filename = "test.xlsx"';
 assert.equal(repetitiveGeneration(Array(6).fill(line).join('\n')),true);
 assert.equal(repetitiveGeneration('A repeated sentence. '.repeat(15)),true);
 assert.equal(repetitiveGeneration('A concise, distinct answer with no repeating lines.'),false);
});
