import test from 'node:test';
import assert from 'node:assert/strict';
import {websiteURLs, aqaPaperPairs} from './research.mjs';

test('only bounded HTTPS URLs are selected',()=>{
  assert.deepEqual(websiteURLs('Read https://example.org/a, https://example.org/a and http://example.org'),['https://example.org/a']);
});
test('match exact subject, component and exam session only',()=>{
  const root='https://filestore.aqa.org.uk/sample-papers-and-mark-schemes/2023/june/';
  const pairs=aqaPaperPairs([{url:root+'AQA-71821-QP-JUN23.PDF'},{url:root+'AQA-71821-MS-JUN23.PDF'},{url:root+'AQA-71822-QP-JUN23.PDF'},{url:root+'AQA-71822-MS-JUN24.PDF'}]);
  assert.equal(pairs.length,1);
  assert.equal(pairs[0].subject,'Psychology');
  assert.equal(pairs[0].session,'JUN23');
});
test('ignore non-AQA lookalikes and modified papers',()=>{
  assert.equal(aqaPaperPairs([{url:'https://example.org/AQA-71821-QP-JUN23.PDF'},{url:'https://example.org/AQA-71821-MS-JUN23.PDF'}]).length,0);
  assert.equal(aqaPaperPairs([{url:'https://filestore.aqa.org.uk/AQA-71821-QP-MQP18A4-JUN23.PDF'},{url:'https://filestore.aqa.org.uk/AQA-71821-MS-JUN23.PDF'}]).length,0);
});
