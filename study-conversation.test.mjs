import test from 'node:test';
import assert from 'node:assert/strict';
import { normalizeChatInput, studyRoute, studyStart, studyResult, studyFallback, studyPrompt } from './engine.mjs';

const request="Topic: Occupiers' Liability — AQA A-Level Law.\n\nUse the Feynman technique on my attached master sheet. Begin with the first legal argument. Ask one question at a time.";
test('Safari-style encoded prompt is recovered without changing URLs or code',()=>{
 assert.equal(normalizeChatInput(encodeURIComponent(request)),request);
 assert.equal(normalizeChatInput('https://example.com/a%20b%20c%20d'),'https://example.com/a%20b%20c%20d');
 assert.equal(normalizeChatInput('const a = "%20%20%20"'),'const a = "%20%20%20"');
 assert.equal(normalizeChatInput('A%20B%20C%20%ZZ'),'A%20B%20C%20%ZZ');
 assert.equal(studyRoute(encodeURIComponent(request),null).topic,"Occupiers' Liability — AQA A-Level Law.");
});
test('study does not intercept unrelated requests or trap the learner',()=>{
 const state=studyStart('Classical conditioning').state;
 for(const text of ['What is the capital of France?','Can you write an email','I want you to explain a different topic','can u help with another subject'])assert.equal(studyRoute(text,state),null);
 assert.equal(studyRoute('I think it is an association.',state).action,'answer');
 assert.equal(studyRoute('Explain that',state).action,'explain');
 assert.equal(studyRoute('Normal chat',state).action,'end');
 assert.equal(studyRoute('I do not want Feynman technique anymore',state).action,'end');
 const paused=studyFallback('end',state,'').state;
 assert.equal(paused.active,false);
 assert.equal(studyRoute('Resume study',paused).action,'resume');
});
test('waiting for material does not grade arbitrary messages',()=>{
 const route=studyRoute(request,null);
 const state=studyStart(route.topic,'','',route).state;
 assert.equal(studyRoute('How are you?',state),null);
 assert.equal(studyRoute('Here is my sheet',state,true).action,'reference');
});
test('model-led opening question requires actual evidence when supplied',()=>{
 const quote='A lawful visitor enters premises with permission.';
 const state=studyStart('Law',quote,'Master sheet',{requiresReference:true,legal:true,firstArgument:true}).state;
 const response={question:'What makes a visitor lawful?',quote};
 assert.equal(studyResult(JSON.stringify(response),'first',state,'').state.question,response.question);
 assert.equal(studyResult(JSON.stringify({...response,quote:'Invented source text'}),'first',state,''),null);
 assert.ok(studyPrompt('first',state,'').includes('one specific question?'));
 assert.ok(!studyPrompt('first',state,'').includes('"feedback":'));
});
