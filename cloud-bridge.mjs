// Streamlit component messages are confined to the enclosing app origin.
const parentOrigin = new URL(document.referrer || location.href).origin;
const post = (type, extra = {}) =>
  parent.postMessage({ isStreamlitMessage: true, type, ...extra }, parentOrigin);
let pending;
addEventListener('message', (event) => {
  if (
    event.source !== parent ||
    event.origin !== parentOrigin ||
    event.data?.type !== 'streamlit:render'
  )
    return;
  const reply = event.data.args?.reply;
  if (reply && pending?.id === reply.id) pending.resolve(reply);
});
post('streamlit:componentReady', { apiVersion: 1 });
// Keep the iframe bounded: the conversation and tools own their scrolling.
// Streamlit's outer page may be independently scrollable on iPad Safari.
document.documentElement.classList.add('embedded-workspace');
let lastHeight=0, resizePending=false;
function sizeCanvas() {
  resizePending=false;
  let available=window.innerHeight||600;
  try {
    if(parent!==window){
      const viewport=parent.visualViewport;
      const fullHeight=viewport?.height||parent.innerHeight||available;
      // Account for the Streamlit header and the iframe's actual top offset.
      // Clamp the offset so outer-page scrolling does not grow the iframe.
      const frame=window.frameElement;
      const top=frame?Math.max(0,frame.getBoundingClientRect().top-(viewport?.offsetTop||0)):64;
      available=fullHeight-Math.min(top,140)-12;
    }
  } catch { /* Cross-origin fallback retains the iframe viewport. */ }
  const next=Math.max(220,Math.floor(available));
  if(next===lastHeight)return;
  lastHeight=next;
  document.documentElement.style.setProperty('--app-height',next+'px');
  post('streamlit:setFrameHeight',{height:next});
}
function scheduleSize(){
  if(resizePending)return;
  resizePending=true;
  requestAnimationFrame(sizeCanvas);
}
try{
  parent.addEventListener('resize',scheduleSize);
  parent.visualViewport?.addEventListener('resize',scheduleSize);
  parent.visualViewport?.addEventListener('scroll',scheduleSize);
}catch{}
window.addEventListener('orientationchange',scheduleSize);
sizeCanvas();
async function request(path, body = '', headers = {}) {
  if (pending) throw Error('Wait for the current file operation to finish.');
  const id = crypto.randomUUID();
  let timer;
  try {
    return await new Promise((resolve, reject) => {
      pending = { id, resolve };
      timer = setTimeout(
        () => reject(Error('Streamlit did not respond. Retry the operation.')),
        90000,
      );
      post('streamlit:setComponentValue', { dataType: 'json', value: { id, path, body, headers } });
    });
  } finally {
    clearTimeout(timer);
    pending = null;
  }
}
// Tab-scoped opaque continuation capability. Never store GitHub tokens,
// authorization codes, or pending publication approvals in browser storage.
const resumeKey='alilm.github.tab.v1', repoKey='alilm.github.selection.v1';
let tabHandle;
function continuationHandle(){
  if(tabHandle)return tabHandle;
  try{
    const prior=sessionStorage.getItem(resumeKey);
    if(/^[a-f0-9]{64}$/.test(prior||''))return tabHandle=prior;
    const fresh=Array.from(crypto.getRandomValues(new Uint8Array(32)),b=>b.toString(16).padStart(2,'0')).join('');
    sessionStorage.setItem(resumeKey,fresh);
    return tabHandle=fresh;
  }catch{return undefined;}
}
function rememberedRepo(){
  try{
    const item=JSON.parse(sessionStorage.getItem(repoKey)||'null');
    if(item&&typeof item.login==='string'&&typeof item.repo==='string')return item;
  }catch{}
  return null;
}
function rememberRepo(state){
  if(!state?.connected||!state.login||!state.repo)return;
  try{sessionStorage.setItem(repoKey,JSON.stringify({login:state.login,repo:state.repo}));}catch{}
}
async function githubCall(payload){
  const resume_handle=continuationHandle();
  const result=await request('github/connect',JSON.stringify({...payload,...(resume_handle?{resume_handle}:{})}));
  if(result.error)throw Error(result.error);
  return result.json;
}
const json = (value, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
window.alIlmCloud = {
  async runtime() {
    const result = await request('runtime');
    if (result.error) throw Error(result.error);
  },
  async repairPython(payload) {
    const result=await request('code/repair',JSON.stringify(payload));
    if(result.error)throw Error(result.error);
    return result.json;
  },
  async testSnippet(payload) {
    const result=await request('code/test-snippet',JSON.stringify(payload));
    if(result.error)throw Error(result.error);
    return result.json;
  },
  async reviewSource(payload) {
    const result=await request('code/review',JSON.stringify(payload));
    if(result.error)throw Error(result.error);
    return result.json;
  },
  async githubConnection(payload) {
    let state=await githubCall(payload);
    // Restore only an explicitly selected repository for the same verified account.
    // The server revalidates actual write access before selection. No publication occurs.
    if(['status','poll'].includes(payload.action)&&state?.connected&&!state.repo){
      const saved=rememberedRepo();
      if(saved&&saved.login===state.login){
        try{state=await githubCall({action:'select',repo:saved.repo});}catch{/* permission changed; show picker */}
      }
    }
    if(payload.action==='select'||payload.action==='status'||payload.action==='poll')rememberRepo(state);
    if(payload.action==='disconnect'){
      try{sessionStorage.removeItem(resumeKey);sessionStorage.removeItem(repoKey);}catch{}
      tabHandle=undefined;
    }
    return state;
  },
  async readRepository(payload) {
    const result=await request('github/read',JSON.stringify(payload));
    if(result.error)throw Error(result.error);
    return result.json;
  },
  async readWebsite(url) {
    const result = await request('web/read', JSON.stringify({url}));
    if (result.error) throw Error(result.error);
    return result.json;
  },
  async search(query, provider) {
    const result = await request('search', JSON.stringify({query,provider}));
    if (result.error) throw Error(result.error);
    return result.json.results;
  },
  async fetch(url, opts) {
    const path = url.slice('/api/'.length);
    if (!['pdf', 'ocr', 'image/inspect', 'office', 'office/read'].includes(path))
      return json(
        {
          error:
            path === 'chat'
              ? 'Load the free browser model in Chat or choose your own model in Settings.'
              : 'This feature needs the personal-host edition. It is unavailable on Community Cloud.',
        },
        400,
      );
    if (
      !confirm(
        'Send this document to the Streamlit server for processing? Use only material you can share. Exclude sensitive personal information.',
      )
    )
      return json({ error: 'Cloud processing cancelled.' }, 400);
    const blob = opts.body instanceof Blob ? opts.body : new Blob([opts.body]);
    if (blob.size > 8000000) return json({ error: 'Choose a file under 8 MB.' }, 400);
    const encoded = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.onerror = () => reject(Error('File read failed.'));
      reader.readAsDataURL(blob);
    });
    const result = await request(path, encoded, opts.headers);
    if (result.error) return json({ error: result.error }, 400);
    if (result.binary)
      return new Response(
        Uint8Array.from(atob(result.binary), (c) => c.charCodeAt(0)),
        { headers: { 'Content-Type': result.mime } },
      );
    return json(result.json);
  },
};
await import('./workspace.mjs');
scheduleSize();
