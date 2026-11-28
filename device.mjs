// File objects are passed directly to WebAssembly. No model or prompt upload.
let runtime,
  modelName = '';
export function deviceModel() {
  return modelName;
}
export async function unloadDevice() {
  if (runtime) await runtime.exit();
  runtime = null;
  modelName = '';
}
export async function loadDevice(file) {
  if (!file || !file.name.toLowerCase().endsWith('.gguf')) throw Error('Choose a local GGUF file.');
  if ((await file.slice(0, 4).text()) !== 'GGUF') throw Error('The file has no GGUF header.');
  let module;
  try {
    module = await import('./device-runtime/wllama.js');
  } catch {
    throw Error('Install the optional browser runtime on the app host first.');
  }
  await unloadDevice();
  const entries = new Map();
  const sessionStorage = {
    isSupported: () => true,
    read: async (key) => entries.get(key) || null,
    write: async (key, stream) => {
      entries.set(key, await new Response(stream).blob());
    },
    getSize: async (key) => entries.get(key)?.size ?? -1,
    list: async () => [...entries].map(([key, blob]) => ({ key, size: blob.size })),
    delete: async (key) => {
      entries.delete(key);
    },
  };
  const engine = new module.Wllama(
    { default: new URL('./device-runtime/wllama.wasm', import.meta.url).href },
    { cacheManager: new module.CacheManager([sessionStorage]) },
  );
  try {
    engine.setCompat({ wasm: new URL('./device-runtime/compat.wasm', import.meta.url).href });
    // A 2K context leaves room for useful code. Device support and RAM still limit it.
    await engine.loadModel([file], { n_ctx: 2048, n_threads: 1, n_gpu_layers: 0 });
    runtime = engine;
    modelName = file.name;
  } catch (err) {
    await engine.exit().catch(() => {});
    throw Error('Device model could not load: ' + err.message);
  }
}
export function codingRequest(messages) {
  const last=messages.filter(m=>m.role==='user').at(-1)?.content||'';
  const current=/\b(?:code|coding|programming|debug|traceback|stack trace|syntax error|refactor|function|script|python|javascript|typescript|html|css|sql|github|repository|api|react|streamlit|unit test|build (?:an? |my |the )?(?:app|website|web app))\b/i;
  if(current.test(last)||/```/.test(last))return true;
  if(/^\s*(?:fix|continue|finish|improve|add|change|update|rewrite|explain|why|it|that|this|now|next|yes|what about)\b/i.test(last)){
    return messages.slice(-5,-1).some(m=>current.test(m.content)||/```/.test(m.content));
  }
  return false;
}
export function generationBudget(effort,coding=false) {
  const standard={Auto:128,Instant:96,Medium:160,High:256,'Extra High':384};
  const code={Auto:512,Instant:256,Medium:384,High:640,'Extra High':768};
  return (coding?code:standard)[effort]||128;
}
export async function reviewAnswer({messages, mode, signal, generate, onDelta=()=>{}, onStage=()=>{}}) {
  const check = () => { if (signal?.aborted) throw new DOMException('Stopped','AbortError'); };
  check();
  if (mode !== 'High' && mode !== 'Extra High') return {answer: await generate(messages,mode,onDelta), review:'not requested'};
  onStage('Drafting');
  const draft = await generate(messages,mode,()=>{});
  check();
  onStage('Reviewing draft');
  let answer=draft, review='draft retained';
  try {
    const revision = await generate([
      ...messages,
      {role:'assistant',content:draft},
      {role:'user',content:'Review your previous answer against my original request and supplied context. Correct factual, mathematical or logical mistakes, contradictions and unsupported claims. Keep correct details, requested code and formatting. Do not invent sources or claim tools were run. Return only the complete improved answer, not a critique or a description of your process. If unsure, state uncertainty.'}
    ],mode,()=>{});
    check();
    // Basic structural safeguards, not a correctness test.
    const fences = text => (text.match(/^```/gm)||[]).length;
    const usable = revision.trim().length >= Math.min(draft.trim().length * 0.55, 600)
      && fences(revision)%2===0
      && (!fences(draft) || fences(revision)>=fences(draft))
      && !/^(?:here (?:is|are) (?:my|the) (?:critique|review)|critique:|review notes:)/i.test(revision.trim());
    if(usable){answer=revision;review='model reviewed';}
  } catch(err) {
    if (signal?.aborted || err?.name==='AbortError') throw err;
    review='review unavailable; draft retained';
  }
  check();
  onStage('Final answer');
  onDelta(answer);
  return {answer,review};
}

export async function deviceChat(messages, mode, signal, onDelta, onStage) {
  if (!runtime) throw Error('Load a device model first.');
  const isCoding = typeof onStage === 'function' && codingRequest(messages);
  const generate = async (input, effort, emit) => {
    const stream = await runtime.createChatCompletion({
      messages: input,
      stream: true,
      abortSignal: signal,
      max_tokens: generationBudget(effort, isCoding),
      temperature: 0,
    });
    let answer = '';
    for await (const packet of stream) {
      const text = packet.choices?.[0]?.delta?.content;
      if (text) { answer += text; emit(text); }
    }
    if (signal?.aborted) throw new DOMException('Stopped', 'AbortError');
    if (!answer.trim()) throw Error('Device model returned no answer.');
    return answer;
  };
  const input = isCoding ? [
    {role:'system',content:'You are a programming assistant. Write real code in fenced Markdown with a language label. For debugging, explain the actual cause using the supplied evidence, then give the corrected code and a test or usage example. Preserve existing requirements. Prefer complete runnable small examples over placeholders. State missing files or dependencies and never claim to have run tests or modified a repository when you have not. If output is too long, provide a complete smaller part and label remaining work.'},
    ...messages.filter(m=>m.role!=='system')
  ] : messages;
  const {answer, review} = await reviewAnswer({messages:input, mode, signal, generate, onDelta, onStage});
  return {
    model: modelName + ' · on device' + (review === 'not requested' ? '' : ' · ' + review),
    response: JSON.stringify({ blocks: [{ type: 'paragraph', text: answer }] }),
  };
}
