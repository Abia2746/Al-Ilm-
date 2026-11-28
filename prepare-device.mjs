import { copyFile, mkdir } from 'node:fs/promises';
const source = new URL('./node_modules/@wllama/wllama/', import.meta.url);
const dest = new URL('./device-runtime/', import.meta.url);
await mkdir(dest, { recursive: true });
for (const [from, to] of [
  ['esm/index.min.js', 'wllama.js'],
  ['esm/wasm/wllama.wasm', 'wllama.wasm'],
  ['LICENCE', 'LICENCE'],
]) {
  await copyFile(new URL(from, source), new URL(to, dest));
}

await copyFile(new URL('../wllama-compat/wasm/wllama.wasm', source), new URL('compat.wasm', dest));
