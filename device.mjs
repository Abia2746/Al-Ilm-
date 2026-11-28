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
    await engine.loadModel([file], { n_ctx: 1024, n_threads: 1, n_gpu_layers: 0 });
    runtime = engine;
    modelName = file.name;
  } catch (err) {
    await engine.exit().catch(() => {});
    throw Error('Device model could not load: ' + err.message);
  }
}
export async function deviceChat(messages, mode, signal, onDelta) {
  if (!runtime) throw Error('Load a device model first.');
  const stream = await runtime.createChatCompletion({
    messages,
    stream: true,
    abortSignal: signal,
    max_tokens: { Auto: 128, Instant: 96, Medium: 160, High: 256, 'Extra High': 384 }[mode],
    temperature: 0,
  });
  let answer = '';
  for await (const packet of stream) {
    const text = packet.choices?.[0]?.delta?.content;
    if (text) {
      answer += text;
      onDelta(text);
    }
  }
  if (signal.aborted) throw new DOMException('Stopped', 'AbortError');
  if (!answer.trim()) throw Error('Device model returned no answer.');
  return {
    model: modelName + ' · on device',
    response: JSON.stringify({ blocks: [{ type: 'paragraph', text: answer }] }),
  };
}
