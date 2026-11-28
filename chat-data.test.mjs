import test from 'node:test';
import assert from 'node:assert/strict';
import {parseCSV,numericCell,analyseDataset} from './analysis-worker.mjs';
test('CSV quoted values and missing cells',()=>{
 const {headers,data}=parseCSV('\uFEFFLabel,Value\n"A, B",2\nC,\nD,4');
 const result=analyseDataset(headers,data);
 assert.equal(result.rowCount,3);
 assert.equal(result.columns[0].mean,3);
 assert.equal(result.columns[0].missing,1);
 assert.equal(result.columns[0].sd,Math.SQRT2);
 assert.equal(result.points[0].label,'A, B');
});
test('mixed and formula-like values are not silently coerced',()=>{
 assert.equal(numericCell('0x10'),null);
 assert.equal(numericCell('=1+1'),null);
 assert.equal(analyseDataset(['Value'],[[1],['unknown']]).numericCount,0);
});
test('statistics use all rows while chart uses a bounded sample',()=>{
 const result=analyseDataset(['Value'],Array.from({length:300},(_,i)=>[i+1]));
 assert.equal(result.columns[0].mean,150.5);
 assert.equal(result.columns[0].sum,45150);
 assert.equal(result.points.length,100);
 assert.equal(result.sampled,true);
});
