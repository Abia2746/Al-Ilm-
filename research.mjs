export async function searchWikipedia(query, request = fetch) {
  if (typeof query !== 'string' || !query.trim() || query.length > 300)
    throw Error('Enter a search of 1–300 characters.');
  const params = new URLSearchParams({
    action: 'query',
    format: 'json',
    formatversion: '2',
    origin: '*',
    generator: 'search',
    gsrsearch: query,
    gsrnamespace: '0',
    gsrlimit: '4',
    prop: 'extracts|info',
    exintro: '1',
    explaintext: '1',
    exlimit: '4',
  });
  const res = await request('https://en.wikipedia.org/w/api.php?' + params, {
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!res.ok) throw Error('Wikipedia search unavailable.');
  const obj = await res.json();
  if (obj.error) throw Error('Wikipedia could not complete this search.');
  return (obj.query?.pages || [])
    .filter(
      (p) => typeof p.extract === 'string' && p.extract.trim() && Number.isSafeInteger(p.lastrevid),
    )
    .sort((a, b) => a.index - b.index)
    .map((p) => ({
      title: p.title,
      text: p.extract.slice(0, 32000),
      url: 'https://en.wikipedia.org/w/index.php?oldid=' + p.lastrevid,
      at: new Date().toISOString(),
    }));
}

export async function verifyDOI(input, expectedTitle = '', request = fetch) {
  const doi = input
    .trim()
    .replace(/^https?:\/\/(?:dx\.)?doi\.org\//i, '')
    .replace(/^doi:\s*/i, '');
  if (!/^10\.\d{4,9}\/[^\s?#]{1,220}$/i.test(doi)) throw Error('Enter a DOI or doi.org link.');
  const res = await request(
    'https://api.crossref.org/works/' + doi.split('/').map(encodeURIComponent).join('/'),
    {
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      redirect: 'error',
    },
  );
  if (!res.ok)
    throw Error(res.status === 404 ? 'No matching Crossref record.' : 'Crossref is unavailable.');
  const item = (await res.json()).message;
  if (item?.DOI?.toLowerCase() !== doi.toLowerCase() || !item.title?.[0])
    throw Error('Registry response did not match the requested DOI.');
  const title = item.title[0],
    authors = (item.author || [])
      .map((a) => [a.given, a.family].filter(Boolean).join(' ') || a.name)
      .filter(Boolean)
      .join(', ');
  const year = item.published?.['date-parts']?.[0]?.[0];
  const norm = (s) =>
    s
      .normalize('NFKC')
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, ' ')
      .trim();
  return {
    title,
    authors,
    year,
    doi: item.DOI,
    url: 'https://doi.org/' + item.DOI,
    match: expectedTitle.trim() ? norm(title) === norm(expectedTitle) : null,
  };
}

function abstractText(value) {
  if (typeof value !== 'string') return '';
  // Crossref abstracts can contain JATS markup. Render the resulting string only as text.
  return value
    .slice(0, 100000)
    .replace(/<\/(?:jats:)?(?:p|title|sec)>/gi, '\n')
    .replace(/<[^>]{1,500}>/g, '')
    .replace(/&(amp|lt|gt|apos|quot|nbsp|#\d+|#x[0-9a-f]+);/gi, (entity, code) => {
      const named = { amp: '&', lt: '<', gt: '>', apos: "'", quot: '"', nbsp: ' ' };
      if (code[0] !== '#') return named[code.toLowerCase()];
      const n = code[1].toLowerCase() === 'x' ? parseInt(code.slice(2), 16) : Number(code.slice(1));
      return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : entity;
    })
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean)
    .join('\n')
    .slice(0, 32000);
}
export async function searchScholarly(query, request = fetch) {
  if (typeof query !== 'string' || !query.trim() || query.length > 300)
    throw Error('Enter a search of 1–300 characters.');
  const params = new URLSearchParams({
    'query.bibliographic': query.trim(),
    filter: 'has-abstract:true',
    rows: '4',
    select: 'DOI,title,abstract,published',
  });
  const response = await request('https://api.crossref.org/works?' + params, {
    credentials: 'omit',
    referrerPolicy: 'no-referrer',
    redirect: 'error',
  });
  if (!response.ok) throw Error('Crossref search is unavailable.');
  const items = (await response.json()).message?.items;
  if (!Array.isArray(items)) throw Error('Crossref returned an unreadable search response.');
  const results = [];
  for (const item of items.slice(0, 4)) {
    if (typeof item?.DOI !== 'string' || !/^10\.\d{4,9}\/[^\s?#\\]{1,220}$/i.test(item.DOI))
      continue;
    const title = abstractText(item.title?.[0]),
      text = abstractText(item.abstract);
    if (!title || !text) continue;
    results.push({
      title,
      text,
      url: 'https://doi.org/' + item.DOI.split('/').map(encodeURIComponent).join('/'),
      date: (item.published?.['date-parts']?.[0]||[]).slice(0,3).map(String).join('-').slice(0,40),
      at: new Date().toISOString(),
    });
  }
  return results;
}

export async function researchBrief(query, searches, rank) {
  if (!query.trim() || query.length > 300)
    throw Error('Enter a public research question up to 300 characters.');
  const responses = await Promise.allSettled(searches.map((provider) => provider.search(query)));
  const failed = [],
    documents = new Map();
  responses.forEach((response, i) => {
    if (response.status === 'rejected') {
      failed.push(searches[i].name);
      return;
    }
    for (const source of response.value) {
      if (!documents.has(source.url))
        documents.set(source.url, { ...source, provider: searches[i].name });
    }
  });
  const hits = [];
  for (const source of documents.values()) {
    // Long abstracts often arrive as one paragraph. Preserve the exact source span for inspection.
    const found = rank(query, [source])[0];
    if (found) hits.push({ ...found, provider: source.provider, date: source.date || '' });
    else if (source.provider === 'GOV.UK' || source.provider === 'Brave' || source.provider === 'Brave (optional)') hits.push({title:source.title,url:source.url,quote:source.text,line:1,score:0,provider:source.provider,date:source.date||''});
  }
  hits.sort((a, b) => b.score - a.score);
  return { query, hits, failed, discovered: documents.size };
}

export function briefText(brief, findings = []) {
  const lines = [
    brief.query,
    '',
    brief.discovered + ' sources discovered; ' + brief.hits.length + ' matching passages.',
  ];
  if (brief.failed.length) lines.push('Unavailable providers: ' + brief.failed.join(', '));
  if (findings.length) {
    lines.push('', 'Model interpretations');
    for (const item of findings) {
      const index = brief.hits.findIndex((hit) => hit.url === item.url && hit.line === item.line);
      if (index < 0) throw Error('A finding has no matching source.');
      lines.push('- ' + item.claim + ' [' + (index + 1) + ']');
    }
  }
  lines.push('', 'Source passages');
  brief.hits.forEach((hit, i) =>
    lines.push(
      '',
      i + 1 + '. ' + hit.title + ' · ' + hit.provider + ' · line ' + hit.line,
      hit.url,
      hit.quote,
    ),
  );
  return lines.join('\n');
}

// Explicit editing requests must never fall through to prose proofreading.
export function codeEditIntent(prompt){
  const text=String(prompt).trim();
  if(/\b(?:do not|don't|never|without)\s+(?:edit|change|modify|update|fix|commit|push|access)\b/i.test(text))return false;
  if(/^\s*(?:what|why|how|when|where|which|is it possible|can i)\b/i.test(text))return false;
  if(/^\s*(?:please\s+)?(?:can|could|would)\s+you\s+(?:explain|tell|teach|show me how)\b/i.test(text))return false;
  return /\b(?:edit|modify|change|fix|update|refactor|patch|implement|commit|push|repair|improve)\b[\s\S]{0,160}\b(?:code|source|repository|repo|codebase|github|script|function|website|app|files?)\b/i.test(text) ||
    /^\s*(?:please\s+)?(?:can you\s+|could you\s+)?(?:edit|modify|change|fix|update|refactor|patch)\s+(?:my\s+|the\s+|this\s+)?[\w./-]+\.(?:py|js|mjs|ts|tsx|jsx|html|css|json|md)\b/i.test(text);
}

const capabilityAction='(?:code|program|write code|help (?:me )?(?:with|to) code|read (?:uploaded |attached )?(?:files|documents)|(?:research|read|browse) (?:public )?(?:websites|webpages|the web)|search (?:the web|online))';
const capabilityQuestion=new RegExp(
  '^(?:(?:can|could|do) (?:u|you) (?:actually )?|are you able to )'+capabilityAction+
  '(?:(?:\\s*,?\\s+(?:and |or )?|\\s*[,/&+]+\\s*)'+capabilityAction+')*[?!. ]*$','i');

// Deterministic routing; model output never authorizes a tool call.
export function selectChatTools(prompt, hasAttachment=false) {
  const text=String(prompt).trim();
  if(!hasAttachment && capabilityQuestion.test(text))return {kind:'chat',capabilities:true};
  const note=text.match(/^(?:please\s+)?(?:remember(?: that)?|save (?:a |this )?note(?: that)?|make a note that)\s+(.+)$/is);
  if(note && note[1].length<=4000)return {kind:'memory',value:note[1].trim()};
  const url=/https?:\/\/[^\s<>]+/i.test(text) || websiteURLs(text).length > 0;
  const web=/\b(?:search (?:the )?(?:web|internet|online)|look up|browse|find (?:online|sources|research|recent|current)|research|latest|up.to.date|current (?:news|price|prices|information|events))\b/i.test(text);
  const noWeb=/\b(?:do not|don't|never|without)\s+(?:search|browse|use the web|research online|look up)\b/i.test(text);
  const artifact=/^(?:please\s+)?(?:create|make|draft|write|generate|prepare)\s+(?:me\s+)?(?:an?\s+|the\s+)?(?:editable (?:document|page)|report|document|memo|essay|letter|study guide|presentation|powerpoint|word document|spreadsheet|excel workbook)\b/i.test(text);
  const unsupported=/^(?:please\s+)?(?:run|execute|test)\s+(?:this |the |my )?(?:code|script|program|tests)|^(?:please\s+)?(?:edit|modify|push|commit|fix|update)\s+(?:my |the |this )?(?:github|repository|repo)\b/i.test(text);
  const repo=githubTarget(text);
  if(codeEditIntent(text)&&!noWeb)return {kind:'github-edit',repo:repo||''};
  if(repo&&!noWeb)return {kind:'github',repo};
  if(unsupported)return {kind:'unsupported'};
  const format=requestedArtifactFormat(text);
  if(!noWeb && deepResearchIntent(text))return {kind:'deep',artifact:true,format};
  if(url && !noWeb)return {kind:'url'};
  return {kind:'chat',research:web&&!noWeb,attachment:Boolean(hasAttachment),artifact:artifact||Boolean(format),format};
}

export function validSearchLink(value) {
  if (typeof value !== 'string' || value.length > 500 || /[\s\\]/.test(value)) return false;
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && !!url.hostname && !url.username && !url.password && !url.port;
  } catch { return false; }
}
export function publicSearchQuery(prompt) {
  return String(prompt).trim().replace(/^(?:please\s+)?(?:search (?:the )?(?:web|internet|online)(?: for)?|look up|browse for|research|find online)\s+/i,'').trim().slice(0,300);
}
export async function chatSearch(query, providers, rank) {
  const brief = await researchBrief(query,providers,rank);
  // Provider relevance is meaningful even when a snippet omits the exact query words.
  // Never fabricate passages; preserve title, text and provenance from the returned index.
  return brief;
}

export function websiteURLs(prompt) {
  const text=String(prompt), explicit=text.match(/https:\/\/[^\s<>"']+/gi)||[];
  // Treat a bare domain as a website only in a clear browsing request.
  if(!explicit.length && /^(?:please\s+)?(?:read|check|visit|open|analyse|analyze|summarise|summarize|explore|navigate|browse)(?:\s+and\s+(?:analyse|analyze|summarise|summarize))?\s+(?:the\s+website\s+)?/i.test(text)){
    const bare=text.match(/(?:^|\s)((?:www\.)?[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)*\.[a-z]{2,24}(?:\/[^\s<>"']*)?)(?=\s|$|[,.!?])/gi)||[];
    for(const domain of bare)explicit.push('https://'+domain.trim());
  }
  return [...new Set(explicit.map(s=>s.replace(/[),.;!?]+$/,'')))].filter(s=>validSearchLink(s)).slice(0,3);
}
export function aqaPaperPairs(links) {
  const groups=new Map();
  for(const link of links||[]){
    if(!validSearchLink(link.url))continue;
    const u=new URL(link.url);
    if(!['www.aqa.org.uk','aqa.org.uk','filestore.aqa.org.uk'].includes(u.hostname))continue;
    let path;
    try { path=decodeURIComponent(u.pathname); } catch { continue; }
    const match=path.match(/AQA-(7182[123]|7192[123]|7162[123])-(QP|MS)-([A-Z]{3}\d{2})(?:\.|_)PDF$/i);
    if(!match)continue;
    const [,code,kind,session]=match.map(v=>v.toUpperCase());
    const key=code+'-'+session;
    const entry=groups.get(key)||{key,code,session,year:'20'+session.slice(-2),subject:({'7182':'Psychology','7192':'Sociology','7162':'Law'})[code.slice(0,4)]};
    entry[kind==='QP'?'paper':'scheme']=link.url;
    groups.set(key,entry);
  }
  return [...groups.values()].filter(x=>x.paper&&x.scheme).sort((a,b)=>b.year.localeCompare(a.year)||a.code.localeCompare(b.code));
}

/** Rank ordinary site links by the user's request; not limited to academic websites. */
export function rankedWebsiteLinks(prompt, links, roots=[], sameOriginOnly=false) {
  const terms = new Set(String(prompt).replace(/https?:\/\/\S+/gi,' ').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]);
  for (const t of ['a','the','this','that','and','of','to','in','on','read','check','analyse','analyze','website','site','page','pages','please','all','follow','links','find','research','explore','browse','relevant','summarise','summarize','its','for','me','from']) terms.delete(t);
  const origins = new Set(roots.filter(validSearchLink).map(x=>new URL(x).origin));
  const seen = new Set(roots.map(x=>x.split('#')[0]));
  const ranked=[];
  for(const link of links||[]){
    if(!link||!validSearchLink(link.url))continue;
    const u=new URL(link.url);
    u.hash='';
    if(seen.has(u.href))continue;
    if(sameOriginOnly && (!origins.has(u.origin)||u.search||/\/(?:login|logout|sign-?in|sign-?out|register|checkout|cart|account|delete|unsubscribe|download-all)(?:\/|$)/i.test(u.pathname)))continue;
    if(/\.(?:zip|exe|dmg|msi|apk|mp4|mp3|woff2?|png|jpg|jpeg|svg|gif|webp)$/i.test(u.pathname))continue;
    seen.add(u.href);
    const title=String(link.title||'').slice(0,300);
    const words=new Set((title+' '+u.pathname.replace(/[-_/]/g,' ')).toLowerCase().match(/[\p{L}\p{N}]+/gu)||[]);
    const score=[...terms].reduce((n,t)=>n+(words.has(t)?2:0),0);
    ranked.push({url:u.href,title:title||u.href.slice(0,300),score});
  }
  return ranked.sort((a,b)=>b.score-a.score);
}
export function wantsWebsiteNavigation(prompt) {
  return /\b(?:explore|navigate|browse|crawl|follow (?:the |relevant )?links|(?:all|multiple|other|related) (?:web)?pages|whole (?:site|website)|deep research|find (?:all |the )?(?:documents|files|pdfs|papers|resources))\b/i.test(prompt);
}

export function deepResearchIntent(prompt) {
  return /\b(?:deep research|research (?:extensively|in depth|comprehensively)|(?:comprehensive|in.depth|multi.source) research|research report|compare (?:multiple |different )?sources|investigate (?:extensively|in depth))\b/i.test(prompt);
}
export function researchPlan(prompt) {
  const topic=String(prompt).replace(/https?:\/\/[^\s<>]+/gi,' ').replace(/^(?:please\s+)?(?:conduct |do |perform |carry out )?(?:a |an )?(?:deep research|comprehensive research|in.depth research|research extensively|research in depth|research report|research)\s*(?:on|into|about|for)?\s*/i,'').replace(/\s+/g,' ').trim().slice(0,240);
  if(!topic) return [];
  return [...new Set([topic, topic+' evidence findings'].map(q=>q.slice(0,300)))];
}
// The plan is deterministic and bounded. Search and read are injected for tests.
export async function runDeepResearch({queries, roots=[], search, read, rank, approveReads=async()=>false, signal, onStage=()=>{}}) {
  const stop=()=>{if(signal?.aborted)throw new DOMException('Stopped','AbortError');};
  const collected=new Map(), failures=[], searched=[], readURLs=[];
  const put=(item)=>{
    if(!item||!validSearchLink(item.url)||typeof item.quote!=='string'||!item.quote.trim())return;
    const previous=collected.get(item.url);
    if(!previous||item.fullText||(!previous.fullText&&(item.score||0)>(previous.score||0)))collected.set(item.url,item);
  };
  for(const query of queries.slice(0,2)){
    stop();onStage('Searching: '+query);
    try{
      const brief=await search(query);
      stop();searched.push(query);
      for(const h of brief.hits.slice(0,8))put({...h,fullText:false});
      for(const name of brief.failed||[])failures.push(name+' unavailable for '+query);
    }catch(err){stop();failures.push('Search failed: '+query);}
  }
  const candidates=[...new Set([...roots,...[...collected.values()].sort((a,b)=>(b.score||0)-(a.score||0)).map(h=>h.url)])].filter(validSearchLink).slice(0,3);
  if(read&&candidates.length&&await approveReads(candidates)){
    for(const url of candidates){
      stop();onStage('Reading: '+url);
      try{
        const page=await read(url);stop();
        if(!validSearchLink(page.url)||typeof page.text!=='string'||!page.text.trim())throw Error('No readable text');
        const found=rank(queries[0]||'', [{title:page.title,url:page.url,text:page.text}])[0];
        const quote=found?.quote||page.text.slice(0,800);
        if(page.url!==url)collected.delete(url);
        put({url:page.url,title:page.title,quote,score:(found?.score||0)+2,provider:page.kind==='pdf'?'PDF text':'Website text',date:'',fullText:true,truncated:!!page.truncated});
        readURLs.push(page.url);
      }catch(err){stop();failures.push('Page unavailable: '+url);}
    }
  }
  stop();
  // Prefer different hostnames, while preserving the rank within each group.
  const sorted=[...collected.values()].sort((a,b)=>Number(b.fullText)-Number(a.fullText)||(b.score||0)-(a.score||0));
  const hosts=new Set(), first=[], rest=[];
  for(const item of sorted){const host=new URL(item.url).hostname;if(hosts.has(host))rest.push(item);else{hosts.add(host);first.push(item);}}
  const sources=[...first,...rest].slice(0,6).map((h,i)=>({id:i+1,title:String(h.title||h.url).slice(0,300),url:h.url,quote:h.quote.slice(0,800),provider:String(h.provider||'Search index').slice(0,60),date:String(h.date||'').slice(0,40),fullText:!!h.fullText,truncated:!!h.truncated}));
  return {queries:searched,sources,failures:[...new Set(failures)].slice(0,20),readURLs};
}

export function requestedArtifactFormat(prompt) {
 const t=String(prompt);
 if(!/\b(?:create|make|draft|write|generate|prepare|export|download|produce|save)\b/i.test(t))return '';
 if(/\b(?:excel|spreadsheet|workbook|xlsx)\b/i.test(t))return 'xlsx';
 if(/\b(?:powerpoint|slides|slide deck|presentation|pptx)\b/i.test(t))return 'pptx';
 if(/\bpdf\b/i.test(t))return 'pdf';
 if(/\b(?:word document|docx|microsoft word)\b/i.test(t))return 'docx';
 return '';
}

export function githubTarget(text){
 const m=String(text).match(/https:\/\/github\.com\/([A-Za-z0-9][A-Za-z0-9-]{0,38})\/([A-Za-z0-9_.-]{1,100})(?=\/|[?#\s<>"')]|$)/i);
 if(!m||['.','..'].includes(m[2]))return null;
 return (m[1]+'/'+m[2]).replace(/\.git$/i,'');
}

export function repositoryIntent(text){return /\b(?:repo(?:sitory|sitories)?|github|codebase|respitorstory|respository|respit(?:o|a)ry|respitory)\b/i.test(String(text));}
export function chooseRepositoryFiles(files,question,limit=5){
 const text=String(question).toLowerCase().replace(/https?:\/\/\S+/g,'');
 const words=[...new Set(text.match(/[a-z][a-z0-9_-]{2,}/g)||[])].filter(w=>!['the','and','can','you','this','that','inspect','analyse','analyze','review','audit','repository','github','website','codebase','please','fix','what','with','from','check','source','files','repo','ilm','my','your','its','actual','identify','problems','using','evidence','propose','improvements','investigation','architecture','architectural','weaknesses','capabilities','quality','investigate','code','coding','response','responses'].includes(w));
 const specificTests=/\b(?:tests?|regression|coverage|pytest|unittest)\b/i.test(text);
 const categories=[
 ['test',/(?:^|\/)(?:test[_-]|tests\/)|\.test\.[a-z]+$/i,-15],
 ['entry',/(?:^|\/)(?:streamlit_app\.py|app\.py|main\.py|index\.html|index\.[jt]sx?|app\.[jt]sx?|main\.[jt]sx?)$/i,13],
 ['ui',/(?:^|\/)(?:workspace|frontend|client|chat|ui|components?|pages?|views?)[./_-]/i,12],
 ['backend',/(?:^|\/)(?:server|backend|api|routes?|cloud_workspace|cloud-bridge)[./_-]/i,11],
 ['model',/(?:^|\/)(?:device|model|local_model|inference|agent|research|engine)[./_-]/i,10],
 ['style',/(?:^|\/)(?:style|styles)[./_-]/i,8],
 ['config',/(?:^|\/)(?:requirements\.txt|package\.json|pyproject\.toml|README\.md)$/i,7],
 ['other',/$^/,3]];
 const ranked=files.filter(f=>f&&typeof f.path==='string'&&f.path.length<=300&&Number.isFinite(f.size)&&f.size>0&&f.size<=250000&&/\.(?:py|mjs|cjs|js|jsx|ts|tsx|html|css|json|toml|md|yaml|yml|txt|go|rs|java|kt|swift|rb|php|vue|svelte)$/i.test(f.path)&&!/(?:^|\/)(?:node_modules|dist|build|vendor|generated|fixtures?|assets)(?:\/|$)|(?:lock\.json|\.min\.js|\.map)$/i.test(f.path)).map(f=>{
 const p=f.path.toLowerCase(),c=categories.find(c=>c[1].test(p)),exact=words.filter(w=>p.includes(w)).length;
 const named=text.split(/\s+/).some(w=>w.replace(/^[`'"]|[`'",;:?!]$/g,'')===p);
 const core=['streamlit_app.py','workspace.mjs','cloud_workspace.py','device.mjs','style.css'].includes(p)?5:0;
 return {...f,category:c?.[0]||'source',named,score:(c?.[2]||3)+core+exact*15+(named?200:0)+(specificTests&&c?.[0]==='test'?30:0)-Math.min(3,p.split('/').length-1)};
 }).filter(f=>f.category!=='test'||specificTests||f.named).sort((a,b)=>b.score-a.score||a.path.localeCompare(b.path));
 const selected=[],used=new Set();
 for(const f of ranked.filter(f=>f.named||f.score>=40).slice(0,Math.max(1,limit-2))){selected.push(f);used.add(f.category);}
 for(const f of ranked){if(selected.length>=limit)break;if(!selected.includes(f)&&!used.has(f.category)){selected.push(f);used.add(f.category);}}
 for(const f of ranked){if(selected.length>=limit)break;if(!selected.includes(f))selected.push(f);}
 return selected;
}
export function repositoryPassage(source,question,max=700){
 const lines=String(source).split(/\r?\n/);
 const terms=[...new Set(String(question).toLowerCase().replace(/https?:\/\/\S+/g,'').match(/[a-z][a-z0-9_]{2,}/g)||[])].filter(w=>!['the','and','can','you','this','that','inspect','analyse','analyze','review','audit','repository','github','website','codebase','please','fix','what','with','from','check','source','files','repo','ilm'].includes(w));
 let best=0,score=-1;
 for(let i=0;i<lines.length;i++){const value=terms.reduce((n,w)=>n+(lines[i].toLowerCase().includes(w)?4:0),0)+(/^\s*(?:export\s+)?(?:async\s+)?(?:function|def|class|import|from|const|let)\b/.test(lines[i])?1:0);if(value>score){score=value;best=i;}}
 let start=Math.max(0,best-2),end=start,quote='';
 while(end<lines.length&&end<start+14){const next=(quote?quote+'\n':'')+lines[end];if(next.length>max){if(!quote){quote=lines[end].slice(0,max);end++;}break;}quote=next;end++;}
 return {quote:quote||String(source).slice(0,max),line:start+1,lastLine:Math.max(start+1,end),lineCount:lines.length};
}


// Narrow automatic operation: append a uniquely named Markdown section.
export function markdownAppendRequest(files,request){
 const text=String(request);
 if(text.length>4000 || /\b(?:insert\s+(?:before|after)|replace\s+(?:the|a)\s+section|remove\s+(?:the|a)\s+section)\b/i.test(text))return null;
 if(!/\b(?:add(?:ing)?|append(?:ing)?)\b[\s\S]{0,140}\bsection\b/i.test(text))return null;
 const heading=text.match(/\bsection\s+(?:titled|called|named)\s+["“]([^"”\r\n]{1,100})["”]/i);
 if(!heading)return null;
 const candidates=files.filter(f=>f.size>0&&f.size<=100000&&/\.md$/i.test(f.path)&&text.toLowerCase().split(/[\s"'\x60(),;:!?]+/).some(w=>w.replace(/\.$/,'')===f.path.toLowerCase()));
 if(candidates.length!==1)return null;
 const marker=/\nSection content \(exact\):[ \t]*\r?\n/i.exec(text);
 return {path:candidates[0].path,heading:heading[1].trim(),literal:marker?text.slice(marker.index+marker[0].length).trim():null};
}

export function appendMarkdownSection(original,heading,body){
 if(typeof original!=='string'||original.length>100000||!original.endsWith('\n')||original.includes('\r')||original.includes('\0'))throw Error('Original must be a supported LF-normalized Markdown file.');
 if(typeof heading!=='string'||!/^[\p{L}\p{N}][\p{L}\p{N} .,&'’()/-]{0,99}$/u.test(heading))throw Error('Choose a simple section title.');
 if(original.split('\n').some(line=>line.replace(/^#{1,6}\s+/,'').replace(/\s+#+\s*$/,'').trim().toLowerCase()===heading.toLowerCase()&&/^#{1,6}\s+/.test(line)))throw Error('That heading already exists. Review an existing-section edit instead.');
 if(typeof body!=='string')throw Error('No section content returned.');
 body=body.trim();
 if(!body||body.length>1800||/[\x00-\x08\x0b-\x1f]/.test(body)||/^\s*(?:#{1,6}\s|~~~|\x60\x60\x60)/m.test(body)||/<\s*\/?\s*[a-z][^>]*>/i.test(body))throw Error('The draft is not a bounded standalone Markdown section. Review manually.');
 const revised=original+(original.endsWith('\n\n')?'':'\n')+'## '+heading+'\n\n'+body+'\n';
 if(revised.length>100000)throw Error('Revised file exceeds the editing limit.');
 return revised;
}


// Tests are supplied by the user, never invented or weakened by the repair model.
export function pythonRepairRequest(files,request){
 const text=String(request);
 if(text.length>5000)return null;
 const marker=/\nTest cases \(JSON\):[ \t]*\r?\n/i.exec(text);
 if(!marker)return null;
 const prefix=text.slice(0,marker.index);
 const match=prefix.match(/\b(?:repair|fix|correct)\s+(?:the\s+)?(?:Python\s+)?function\s+[\x60"']?([A-Za-z_][A-Za-z0-9_]{0,79})[\x60"']?\s+in\s+[\x60"']?([A-Za-z0-9_/-]+\.py)[\x60"']?(?=\s|[.,;:]|$)/i);
 if(!match)return null;
 const file=files.find(f=>f.path===match[2]&&f.size>0&&f.size<=100000);
 if(!file)return null;
 let cases;
 let tail=text.slice(marker.index+marker[0].length).trim().replace(/[\u201c\u201d]/g,'"').replace(/\u2212/g,'-');
 // Accept pasted Markdown fences and an optional app-generated context suffix.
 if(/^\x60\x60\x60(?:json)?[ \t]*\r?\n/i.test(tail))tail=tail.replace(/^\x60\x60\x60(?:json)?[ \t]*\r?\n/i,'');
 let depth=0,inString=false,escaped=false,end=-1;
 if(tail[0]==='['){
   for(let i=0;i<tail.length;i++){
     const c=tail[i];
     if(inString){if(escaped)escaped=false;else if(c==='\\')escaped=true;else if(c==='"')inString=false;continue;}
     if(c==='"')inString=true;
     else if(c==='[')depth++;
     else if(c===']'&&--depth===0){end=i+1;break;}
   }
 }
 if(end<0)throw Error('The test list is incomplete. Paste the complete JSON array, including its closing bracket.');
 const remainder=tail.slice(end).trim().replace(/^\x60\x60\x60(?:\s|$)/,'').trim();
 if(remainder&&!/^(?:Context selected|Follow-up instruction:)/i.test(remainder))throw Error('Unexpected text after the test array. Put further instructions before Test cases (JSON).');
 try{cases=JSON.parse(tail.slice(0,end));}catch{throw Error('The test array is not valid JSON. Use double quotes around args and expected, with no trailing comma.');}
 if(!Array.isArray(cases)||cases.length<1||cases.length>10||JSON.stringify(cases).length>1200||!cases.every(c=>c&&typeof c==='object'&&Array.isArray(c.args)&&Object.hasOwn(c,'expected')))throw Error('Supply one to ten bounded test cases with args and expected.');
 return {path:file.path,function:match[1],cases,goal:prefix.slice(0,800)};
}
export function extractPythonReplacement(answer){
 const text=String(answer).trim();
 const fenced=text.match(/^\x60\x60\x60(?:python|py)?\s*\r?\n([\s\S]+?)\r?\n\x60\x60\x60$/i);
 const code=(fenced?fenced[1]:text).trimEnd()+'\n';
 if(code.length>5000||!/^def [A-Za-z_][A-Za-z0-9_]*\(/.test(code)||/\x60\x60\x60/.test(code))throw Error('Model did not return a bounded replacement function.');
 return code;
}


// Automatic scoped edit discovery. Paths and spans come from retrieved data, never
// from a model's unverified file name or line number.
const EDITABLE=/\.(?:py|mjs|js|jsx|ts|tsx|html|css|md|txt|json)$/i;
export function automaticEditFiles(files,goal){
 const text=String(goal).replace(/https?:\/\/\S+/g,'');
 const words=new Set(text.toLowerCase().split(/[\s"'`(),;:!?]+/).map(w=>w.replace(/\.$/,'')));
 const editable=files.filter(f=>f.size>0&&f.size<=250000&&EDITABLE.test(f.path)&&!/(?:^|\/)(?:node_modules|dist|build|vendor|generated|assets)(?:\/|$)|(?:lock\.json|\.min\.js)$/i.test(f.path));
 const named=editable.filter(f=>words.has(f.path.toLowerCase()));
 if(named.length>1)throw Error('This request explicitly names multiple files. Coordinated multi-file editing is not supported yet.');
 if(named.length===1)return [{...named[0],explicit:true}];
 return chooseRepositoryFiles(editable,text,4).map(f=>({...f,explicit:false}));
}

export function scopedEditRegion(source,goal,explicit=false){
 if(typeof source!=='string'||!source.endsWith('\n')||source.includes('\r')||source.includes('\0')||source.length>250000)return null;
 if(source.length<=900&&explicit)return {start:0,end:source.length,original:source,score:100};
 const ignore=new Set('please can could would you my the this that fix change modify update improve edit repair refactor patch code source file files repository github website app function actual use using from with make want must should add remove replace preserve all existing tests test only behavior behaviour implement correct error bug'.split(' '));
 const terms=[...new Set(String(goal).replace(/https?:\/\/\S+/g,'').replace(/[\w./-]+\.(?:py|mjs|js|jsx|ts|tsx|html|css|md|txt|json)\b/gi,'').toLowerCase().match(/[a-z_$][a-z0-9_$-]{2,}/g)||[])].filter(t=>!ignore.has(t));
 if(!terms.length)return null;
 const lines=source.slice(0,-1).split('\n').map(l=>l+'\n');
 const offsets=[0];
 for(const line of lines)offsets.push(offsets.at(-1)+line.length);
 const weights=lines.map(l=>terms.reduce((n,t)=>n+(l.toLowerCase().includes(t)?(new RegExp('(?:^|[^a-z0-9_$])'+t.replace(/[$]/g,'\\$&')+'(?:$|[^a-z0-9_$])','i').test(l)?4:2):0),0));
 let best=-1;
 for(let i=0;i<weights.length;i++)if(weights[i]>(best<0?0:weights[best]))best=i;
 if(best<0)return null;
 if(source.length<=900)return {start:0,end:source.length,original:source,score:weights[best]+(explicit?100:0)};
 // Include surrounding complete physical lines; never clip a source line.
 let lo=best,hi=best+1;
 if(lines[best].length>900)return null;
 for(let distance=1;distance<=8;distance++){
  if(lo>0&&offsets[hi]-offsets[lo-1]<=900)lo--;
  if(hi<lines.length&&offsets[hi+1]-offsets[lo]<=900)hi++;
 }
 return {start:offsets[lo],end:offsets[hi],original:source.slice(offsets[lo],offsets[hi]),score:weights[best]+(explicit?100:0)};
}
export function applyScopedEdit(source,region,answer){
 if(!region||!Number.isInteger(region.start)||!Number.isInteger(region.end)||region.start<0||region.end>source.length||region.end<=region.start||source.slice(region.start,region.end)!==region.original)throw Error('The source selection changed.');
 const text=String(answer).trim();
 const match=text.match(/^\x60\x60\x60[\w+#.-]{0,32}[^\S\r\n]*\r?\n([\s\S]+?)\r?\n\x60\x60\x60$/);
 if(!match)throw Error('Model did not return exactly one complete fenced replacement.');
 const replacement=match[1]+'\n';
 if(replacement.length>3200||replacement.includes('\0')||replacement.includes('\r')||replacement.includes('\x60\x60\x60')||!replacement.trim()||replacement===region.original)throw Error('Model returned an invalid or unchanged replacement.');
 const revised=source.slice(0,region.start)+replacement+source.slice(region.end);
 if(revised.length>250000)throw Error('The proposed source exceeds the review limit.');
 return revised;
}


// Deep research v2: bounded, public, traceable source investigation.
export function advancedResearchPlan(prompt){
 const topic=researchPlan(prompt)[0]||'';
 if(!topic)return [];
 return [...new Set([topic,topic+' primary evidence official sources',topic+' limitations conflicting evidence'].map(q=>q.slice(0,300)))];
}
export async function searchEuropePMC(query,request=fetch){
 if(typeof query!=='string'||!query.trim()||query.length>300)throw Error('Invalid research query.');
 const params=new URLSearchParams({query:query.trim(),format:'json',resultType:'core',pageSize:'6'});
 const response=await request('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+params,{credentials:'omit',referrerPolicy:'no-referrer',redirect:'error'});
 if(!response.ok)throw Error('Europe PMC unavailable.');
 const results=(await response.json()).resultList?.result;
 if(!Array.isArray(results))throw Error('Invalid Europe PMC response.');
 return results.slice(0,6).flatMap(p=>{
   const title=abstractText(p.title),text=abstractText(p.abstractText);
   if(!title||!text||!/^[A-Z]{2,5}$/.test(p.source||'')||!/^[A-Za-z0-9._-]{1,80}$/.test(p.id||''))return [];
   const doi=typeof p.doi==='string'&&/^10\.\d{4,9}\/[^\s?#\\]{1,220}$/i.test(p.doi)?'https://doi.org/'+p.doi.split('/').map(encodeURIComponent).join('/'):'';
   return [{title,text,url:doi||'https://europepmc.org/article/'+p.source+'/'+p.id,date:String(p.firstPublicationDate||p.pubYear||'').slice(0,40),at:new Date().toISOString()}];
 });
}
export function researchIdentity(source){
 const url=new URL(source.url);url.hash='';
 for(const key of [...url.searchParams.keys()])if(/^utm_|^(?:fbclid|gclid)$/i.test(key))url.searchParams.delete(key);
 if(url.hostname==='doi.org'||url.hostname==='dx.doi.org'){
   try{return 'doi:'+decodeURIComponent(url.pathname).toLowerCase();}catch{}
 }
 return url.href;
}
export function researchDiversity(items){
 const sorted=[...items].sort((a,b)=>Number(!!b.root)-Number(!!a.root)||Number(!!b.fullText)-Number(!!a.fullText)||(b.score||0)-(a.score||0));
 const seen=new Set(),titles=new Set(),first=[],rest=[];
 for(const h of sorted){
   const key=researchIdentity(h),title=String(h.title||'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
   if(seen.has(key)||(title.length>=30&&titles.has(title)))continue;
   seen.add(key);if(title.length>=30)titles.add(title);
   const host=new URL(h.url).hostname.replace(/^www\./,'');
   if(first.some(x=>new URL(x.url).hostname.replace(/^www\./,'')===host))rest.push(h);else first.push(h);
 }
 return [...first,...rest];
}
export async function investigateResearch({queries,roots=[],search,read,rank,signal,onEvent=()=>{},onStage=()=>{}}){
 const stop=()=>{if(signal?.aborted)throw new DOMException('Stopped','AbortError');};
 const hits=new Map(),failures=[],searched=[],readURLs=[],attempted=new Set(),links=[];
 const put=h=>{
   if(!h||!validSearchLink(h.url)||typeof h.quote!=='string'||!h.quote.trim())return;
   const key=researchIdentity(h),old=hits.get(key);
   if(!old||h.fullText||(!old.fullText&&(h.score||0)>(old.score||0)))hits.set(key,h);
 };
 const runQuery=async q=>{
   stop();onStage('Searching: '+q);
   try{const brief=await search(q);stop();searched.push(q);let found=0;
     for(const h of (brief.hits||[]).slice(0,12)){if(validSearchLink(h.url)){put({...h,fullText:false});found++;}}
     for(const name of brief.failed||[])failures.push(name+' unavailable for '+q);
     onEvent('Searched: '+q+' · '+found+' returned matches');
   }catch(err){stop();failures.push('Search failed: '+q);onEvent('Could not search: '+q);}
 };
 for(const q of queries.slice(0,3))await runQuery(q);
 const first=queries[0]||'';
 if(first&&(hits.size<8||researchDiversity([...hits.values()]).length<6)){const follow=(first+' review evidence').slice(0,300);if(!queries.includes(follow))await runQuery(follow);}
 const readOne=async (url,root=false)=>{
   stop();if(!validSearchLink(url)||attempted.has(researchIdentity({url}))||attempted.size>=8)return;
   attempted.add(researchIdentity({url}));onStage('Reading: '+url);
   try{
     const page=await read(url);stop();
     if(!validSearchLink(page.url)||typeof page.text!=='string'||!page.text.trim())throw Error('No readable page text.');
     const prior=hits.get(researchIdentity({url}));
     const found=rank(first,[{title:page.title,url:page.url,text:page.text}])[0];
     // Prefer a relevant exact excerpt, not a generated summary.
     const quote=found?.quote&&page.text.includes(found.quote)?found.quote:page.text.slice(0,800);
     if(researchIdentity({url:page.url})!==researchIdentity({url}))hits.delete(researchIdentity({url}));
     put({url:page.url,title:page.title,quote,score:Math.max(prior?.score||0,found?.score||0)+2,provider:page.kind==='pdf'?'PDF extract':'Website extract',date:prior?.date||'',fullText:true,truncated:!!page.truncated,root,line:found?.line||1});
     readURLs.push(page.url);
     links.push(...rankedWebsiteLinks(first,page.links||[],[page.url],true).filter(x=>x.score>0).slice(0,2));
     onEvent('Read '+String(page.title||page.url).slice(0,140)+(page.truncated?' · partial text':''));
   }catch(err){stop();failures.push('Page unavailable: '+url);onEvent('Could not read '+url);}
 };
 if(read){
   for(const url of roots.filter(validSearchLink).slice(0,3))await readOne(url,true);
   const ranked=researchDiversity([...hits.values()]).filter(h=>!h.fullText);
   for(const h of ranked.slice(0,Math.max(0,6-attempted.size)))await readOne(h.url);
   for(const h of links.sort((a,b)=>b.score-a.score).slice(0,4)){if(attempted.size>=8)break;await readOne(h.url);}
 }
 stop();
 const sources=researchDiversity([...hits.values()]).slice(0,12).map((h,i)=>({id:i+1,title:String(h.title||h.url).slice(0,300),url:h.url,quote:h.quote.slice(0,800),provider:String(h.provider||'Search index').slice(0,60),date:String(h.date||'').slice(0,40),fullText:!!h.fullText,truncated:!!h.truncated,...(Number.isSafeInteger(h.line)?{line:h.line}:{})}));
 return {queries:searched,sources,failures:[...new Set(failures)].slice(0,30),readURLs:[...new Set(readURLs)],attempted:attempted.size,discovered:hits.size};
}

// Validate attribution mechanically, not semantic entailment. The exact
// supporting quotation must exist in the retained evidence.
export function checkedResearchClaim(raw,sources){
 if(typeof raw!=='string'||raw.length>5000)return null;
 let obj;
 try{obj=JSON.parse(raw.trim().replace(/^\x60\x60\x60(?:json)?\s*\n/i,'').replace(/\n\x60\x60\x60$/,''));}catch{return null;}
 if(!obj||typeof obj.claim!=='string'||!obj.claim.trim()||obj.claim.length>600||!Array.isArray(obj.evidence)||!obj.evidence.length||obj.evidence.length>3)return null;
 if(/https?:\/\/|\[\d+\]|[<>]/i.test(obj.claim))return null;
 const refs=[];
 for(const e of obj.evidence){
   const source=sources.find(s=>s.id===e?.id);
   if(!source||typeof e.quote!=='string'||e.quote.length<24||e.quote.length>500||!source.quote.includes(e.quote))return null;
   refs.push({id:source.id,quote:e.quote});
 }
 const numbers=v=>String(v).match(/[-+]?\d+(?:[.,]\d+)?%?/g)||[];
 const supported=new Set(refs.flatMap(e=>numbers(e.quote)));
 if(numbers(obj.claim).some(n=>!supported.has(n)))return null;
 return {claim:obj.claim.trim(),refs};
}
