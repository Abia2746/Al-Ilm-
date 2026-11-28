// Optional inference on the personal computer. Load only the supplied file.
import { getLlama, LlamaChatSession } from 'node-llama-cpp';
import path from 'node:path';
let input = '';
for await (const chunk of process.stdin) input += chunk;
const { messages, mode, modelPath, schema, stream } = JSON.parse(input);
const llama = await getLlama({ gpu: false, build: 'never' });
const model = await llama.loadModel({ modelPath });
const requestedContext = Number(process.env.ALILM_CONTEXT_TOKENS || 2048);
if (!Number.isInteger(requestedContext) || requestedContext < 1024 || requestedContext > 32768)
  throw Error('ALILM_CONTEXT_TOKENS must be between 1024 and 32768.');
const context = await model.createContext({
  contextSize: Math.min(requestedContext, model.trainContextSize || requestedContext),
  threads: 4,
});
try {
  const session = new LlamaChatSession({
    contextSequence: context.getSequence(),
    systemPrompt:
      messages.find((m) => m.role === 'system')?.content ||
      'You are a helpful study assistant. Answer the user directly. When uncertain, say so.',
  });
  const prior = messages
    .slice(0, -1)
    .filter((m) => m.role !== 'system')
    .map((m) =>
      m.role === 'user'
        ? { type: 'user', text: m.content }
        : { type: 'model', response: [m.content] },
    );
  if (prior.length) session.setChatHistory([...session.getChatHistory(), ...prior]);
  const review = mode === 'Extra High' && !schema;
  let question = messages.at(-1).content;
  if (review) {
    const draft = await session.prompt(question, { temperature: 0, seed: 7, maxTokens: 384 });
    if (!draft.trim()) throw Error('Empty first response.');
    question =
      'Review your preceding answer against the original request. Check factual and numerical claims, preserve the requested format and correct any errors. Return only your final answer.';
  }
  const answer = await session.prompt(question, {
    onTextChunk: stream
      ? (text) => process.stdout.write(JSON.stringify({ delta: text }) + '\n')
      : undefined,
    grammar: schema ? await llama.createGrammarForJsonSchema(schema) : undefined,
    temperature: 0,
    seed: 7,
    maxTokens: { Instant: 128, Medium: 256, High: 512, 'Extra High': 768 }[mode],
  });
  if (!answer.trim()) throw Error('Empty local response.');
  const result = {
    model: path.basename(modelPath) + (review ? ' · two-pass review' : ''),
    response: schema ? answer : JSON.stringify({ blocks: [{ type: 'paragraph', text: answer }] }),
  };
  process.stdout.write(JSON.stringify(stream ? { final: result } : result) + (stream ? '\n' : ''));
} finally {
  await context.dispose();
  await model.dispose();
  await llama.dispose();
}
