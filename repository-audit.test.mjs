import test from 'node:test';
import assert from 'node:assert/strict';
import {chooseRepositoryFiles,repositoryPassage,repositoryIntent} from './research.mjs';

const files=[
 {path:'streamlit_app.py',size:2000},{path:'workspace.mjs',size:148018},
 {path:'cloud_workspace.py',size:7000},{path:'device.mjs',size:9000},
 {path:'README.md',size:3000},{path:'style.css',size:9000},
 {path:'test_source.py',size:2000},{path:'node_modules/main.js',size:400},
 {path:'large.js',size:250001}
];
test('general inspection includes core architecture and large main UI file',()=>{
 const chosen=chooseRepositoryFiles(files,'Inspect repository');
 assert.equal(chosen.length,5);
 for(const path of ['streamlit_app.py','workspace.mjs','cloud_workspace.py','device.mjs','style.css']) assert.ok(chosen.some(f=>f.path===path));
 assert.ok(!chosen.some(f=>f.path.includes('node_modules')||f.path==='large.js'));
});
test('explicit source requests take priority',()=>{
 assert.equal(chooseRepositoryFiles(files,'Fix style.css scrolling')[0].path,'style.css');
});
test('line evidence is a literal bounded excerpt',()=>{
 const text='import x\n\nfunction foo() {\nreturn 1;\n}\nfunction scrolling() {\nreturn 2;\n}';
 const hit=repositoryPassage(text,'fix scrolling');
 assert.ok(hit.quote.includes('scrolling'));
 assert.ok(hit.quote.length<=700);
 assert.equal(hit.quote,text.split('\n').slice(hit.line-1,hit.lastLine).join('\n'));
});
test('repository intent handles common typing mistakes',()=>{
 assert.ok(repositoryIntent('Can you inspect my ilm respitorstory'));
 assert.ok(repositoryIntent('Review my codebase'));
 assert.equal(repositoryIntent('Explain attachment theory'),false);
});

test('general product audit does not select unrelated test fixtures',()=>{
 const all=[...files,{path:'index.html',size:2000},{path:'github_connection.py',size:10000},{path:'test_github_connection.py',size:3000},{path:'chat-data.test.mjs',size:2000}];
 const question='Inspect my Al-Ilm repository. Investigate the interface, coding capabilities, response quality and architectural weaknesses. Identify problems using actual source-code evidence and propose improvements.';
 const chosen=chooseRepositoryFiles(all,question);
 assert.deepEqual(chosen.map(f=>f.path),['streamlit_app.py','workspace.mjs','cloud_workspace.py','device.mjs','style.css']);
 assert.equal(chooseRepositoryFiles(all,'Inspect test_github_connection.py')[0].path,'test_github_connection.py');
});
