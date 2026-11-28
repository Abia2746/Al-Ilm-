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
function sizeCanvas() {
  let height = 600;
  try {
    height = parent.visualViewport?.height || parent.innerHeight || height;
  } catch {}
  document.documentElement.style.setProperty('--app-height', Math.max(300, height - 96) + 'px');
}
sizeCanvas();
try {
  parent.visualViewport?.addEventListener('resize', sizeCanvas);
} catch {}
const height = () =>
  post('streamlit:setFrameHeight', {
    height: Math.ceil(document.body.getBoundingClientRect().height) + 20,
  });
new ResizeObserver(height).observe(document.body);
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
const json = (value, status = 200) =>
  new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
window.alIlmCloud = {
  async runtime() {
    const result = await request('runtime');
    if (result.error) throw Error(result.error);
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
height();
