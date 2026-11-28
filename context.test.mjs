import test from 'node:test';
import assert from 'node:assert/strict';
import {estimatedTokens, fitDeviceContext} from './device.mjs';

test('short history preserved in order',()=>{
 const m=[{role:'system',content:'Be helpful'},{role:'user',content:'First'},{role:'assistant',content:'Answer'},{role:'user',content:'Next'}];
 assert.deepEqual(fitDeviceContext(m,256).messages,m);
});
test('old turns omitted as complete pairs',()=>{
 const result=fitDeviceContext([{role:'user',content:'x'.repeat(5000)},{role:'assistant',content:'Old'},{role:'user',content:'New'}],640);
 assert.equal(result.omitted,2);assert.deepEqual(result.messages,[{role:'user',content:'New'}]);
});
test('large reference trimmed without losing question',()=>{
 const result=fitDeviceContext([{role:'user',content:'Project context:\n'+'x'.repeat(6000)+'\n\nRequest:\nExplain memory'}],640);
 assert.equal(result.clipped,true);assert.ok(result.messages.at(-1).content.endsWith('Explain memory'));
});
test('oversize standalone question explicitly rejected',()=>{
 assert.throws(()=>fitDeviceContext([{role:'user',content:'x'.repeat(6000)}],640),/exceeds/);
});
test('Unicode estimate accounts for non-ASCII input',()=>assert.ok(estimatedTokens('العربية')>estimatedTokens('english')));
