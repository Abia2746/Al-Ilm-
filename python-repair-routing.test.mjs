import test from 'node:test';
import assert from 'node:assert/strict';
import {pythonRepairRequest,extractPythonReplacement} from './research.mjs';
test('explicit repair with user-supplied JSON test cases',()=>{
 const prompt='Repair function multiply in benchmarks/repair_fixture.py. Fix arithmetic.\nTest cases (JSON):\n[{"args":[2,3],"expected":6}]';
 const result=pythonRepairRequest([{path:'benchmarks/repair_fixture.py',size:100}],prompt);
 assert.equal(result.function,'multiply');
 assert.equal(result.path,'benchmarks/repair_fixture.py');
 assert.equal(result.cases[0].expected,6);
 assert.equal(pythonRepairRequest([{path:'unrelated.py',size:100}],prompt),null);
});
test('complete replacement required',()=>{
 assert.equal(extractPythonReplacement('\x60\x60\x60python\ndef multiply(a,b):\n    return a*b\n\x60\x60\x60'),'def multiply(a,b):\n    return a*b\n');
 assert.throws(()=>extractPythonReplacement('The code should multiply.'));
});
