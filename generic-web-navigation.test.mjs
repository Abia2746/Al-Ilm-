import test from 'node:test';
import assert from 'node:assert/strict';
import {rankedWebsiteLinks,wantsWebsiteNavigation,websiteURLs,selectChatTools} from './research.mjs';

test('ordinary company and university sites rank by request rather than academic keywords',()=>{
 const links=[{title:'Company careers',url:'https://example.org/careers'},{title:'Company privacy policy',url:'https://example.org/privacy'},{title:'Research institute',url:'https://university.example/research'}];
 assert.equal(rankedWebsiteLinks('Explore company privacy policy',links,['https://example.org'])[0].url,'https://example.org/privacy');
 assert.equal(rankedWebsiteLinks('Explore research institute',links,['https://example.org'])[0].url,'https://university.example/research');
});
test('automatic navigation stays within origin and skips account actions and query URLs',()=>{
 const links=[{url:'https://example.org/privacy',title:'Privacy'},{url:'https://example.org/logout',title:'Privacy logout'},{url:'https://example.org/page?x=1',title:'Privacy page'},{url:'https://other.example/privacy',title:'Privacy'},{url:'https://example.org/privacy#section',title:'Privacy duplicate'}];
 assert.deepEqual(rankedWebsiteLinks('Explore privacy pages',links,['https://example.org'],true).map(x=>x.url),['https://example.org/privacy']);
});
test('explicit navigation and bare domains route into website reader',()=>{
 assert.equal(wantsWebsiteNavigation('Explore relevant pages'),true);
 assert.equal(wantsWebsiteNavigation('Summarise this page'),false);
 assert.deepEqual(websiteURLs('Check example.org'),['https://example.org']);
 assert.equal(selectChatTools('Read example.org').kind,'url');
 assert.deepEqual(websiteURLs('Explain example.org as a domain name'),[]);
});
