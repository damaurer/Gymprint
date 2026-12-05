#!/usr/bin/env node
// KI-Stub für Lasttests (#126, ADR 0099): antwortet wie die Chat-API von Mistral (/v1/chat/completions, mit und ohne
// Strom), damit Gymprint ihn über eine eigene Region als Anbieter nutzt (gymprint.ai.regions.mistral.loadtest). Kein
// echtes Modell, keine Kosten. Einstellbar über Umgebung oder zur Laufzeit (POST /__stub/config):
//
//   ttftMs            Zeit bis zum ersten Token (800)
//   tokensPerSecond   Tokens je Sekunde im Strom (40)
//   answerTokens      Länge einer Antwort in Tokens (120)
//   rate429           Anteil der Anfragen mit 429 und Retry-After (0)
//   failureRate       Anteil der Anfragen mit 503 (0)
//   down              true: jede Anfrage 503 (Ausfall des Anbieters)
//   toolCallRate      Anteil der ersten Runden mit einem Werkzeugaufruf, wenn Werkzeuge angeboten werden (0)
//
// Strukturierte Ausgabe (response_format json_schema) füllt der Stub aus dem Schema; UUIDs aus dem Prompt
// (Kandidaten) setzt er in Felder mit „id“ im Namen. GET /__stub/stats zählt Anfragen, Ströme und Fehler.
import { randomUUID } from 'node:crypto';
import { createServer } from 'node:http';

const env = process.env;
const settings = {
  ttftMs: Number(env.AI_STUB_TTFT_MS ?? 800),
  tokensPerSecond: Number(env.AI_STUB_TOKENS_PER_SECOND ?? 40),
  answerTokens: Number(env.AI_STUB_ANSWER_TOKENS ?? 120),
  rate429: Number(env.AI_STUB_RATE_429 ?? 0),
  failureRate: Number(env.AI_STUB_FAILURE_RATE ?? 0),
  down: env.AI_STUB_DOWN === 'true',
  toolCallRate: Number(env.AI_STUB_TOOL_CALL_RATE ?? 0),
};
const stats = { requests: 0, streams: 0, structured: 0, toolCalls: 0, rejected429: 0, failed: 0, active: 0, maxActive: 0 };

const WORDS = 'Gute Frage . Für dein Ziel empfehle ich drei Einheiten pro Woche mit sauberer Technik , ausreichend Pause und langsamer Steigerung der Last'.split(' ');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const tokens = (text) => Math.max(1, Math.ceil(text.length / 4));

/** Beispielwert zu einem JSON-Schema; `ids` sind UUIDs aus dem Prompt für Felder wie exerciseId. */
export function sample(schema, root = schema, ids = [], name = '', depth = 0, used = new Set()) {
  if (!schema || depth > 12) return null;
  const next = (child, key = name, list = ids) => sample(child, root, list, key, depth + 1, used);
  if (schema.$ref) {
    const path = schema.$ref.replace(/^#\//, '').split('/');
    return next(path.reduce((node, key) => node?.[key], root));
  }
  if (schema.const !== undefined) return schema.const;
  if (schema.enum) {
    // Unterschiedliche Werte bevorzugen (z. B. verschiedene Übungen je Position eines Tages)
    const values = schema.enum.filter((value) => value !== null);
    const distinct = /id$|^day$/i.test(name);
    const value = (distinct ? values.find((v) => !used.has(`${name}:${v}`)) : undefined) ?? values[0] ?? null;
    used.add(`${name}:${value}`);
    return value;
  }
  for (const key of ['anyOf', 'oneOf', 'allOf']) {
    if (schema[key]) {
      const option = schema[key].find((s) => s.type !== 'null') ?? schema[key][0];
      return next(option);
    }
  }
  const type = Array.isArray(schema.type) ? (schema.type.find((t) => t !== 'null') ?? 'null') : schema.type;
  switch (type) {
    case 'object': {
      const result = {};
      for (const [key, child] of Object.entries(schema.properties ?? {})) result[key] = next(child, key);
      return result;
    }
    case 'array': {
      // So kurz wie erlaubt; Listen mit einem Feld „day“ (Änderungen eines Programmvorschlags) einmal je Tag
      const days = schema.items?.properties?.day?.enum?.length;
      const count = Math.min(schema.minItems ?? days ?? 0, schema.maxItems ?? Infinity);
      return Array.from({ length: count }, (_, i) => next(schema.items ?? {}, name, ids.slice(i).concat(ids.slice(0, i))));
    }
    case 'string':
      if (/id$/i.test(name) && ids.length > 0) return ids[0];
      if (schema.format === 'uuid') return randomUUID();
      if (schema.format === 'date-time') return new Date().toISOString();
      if (schema.format === 'date') return new Date().toISOString().slice(0, 10);
      return 'Lasttest';
    case 'integer':
    case 'number': {
      const min = schema.minimum ?? schema.exclusiveMinimum ?? 1;
      const max = schema.maximum ?? schema.exclusiveMaximum ?? Math.max(min, 10);
      const value = Math.min(max, Math.max(min, 3));
      return type === 'integer' ? Math.round(value) : value;
    }
    case 'boolean':
      return false;
    case 'null':
      return null;
    default:
      return null;
  }
}

function answerText() {
  return Array.from({ length: settings.answerTokens }, (_, i) => WORDS[i % WORDS.length]).join(' ');
}

function choose(request) {
  const prompt = (request.messages ?? []).map((m) => (typeof m.content === 'string' ? m.content : JSON.stringify(m.content ?? ''))).join('\n');
  const usage = { prompt_tokens: tokens(prompt), completion_tokens: 0, total_tokens: 0 };
  const format = request.response_format;
  if (format?.type === 'json_schema' && format.json_schema?.schema) {
    stats.structured++;
    const ids = [...new Set(prompt.match(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/g) ?? [])];
    const content = JSON.stringify(sample(format.json_schema.schema, format.json_schema.schema, ids));
    return { content, usage: { ...usage, completion_tokens: tokens(content) } };
  }
  const last = request.messages?.at(-1);
  if (request.tools?.length && last?.role !== 'tool') {
    // Verbindungstest der Administration (#96): verlangt ausdrücklich ein Werkzeug mit einem Code
    const named = request.tools.find((t) => typeof last?.content === 'string' && last.content.includes(t.function?.name));
    if (named || Math.random() < settings.toolCallRate) {
      stats.toolCalls++;
      const tool = named ?? request.tools.find((t) => /^get_/.test(t.function?.name)) ?? request.tools[0];
      const code = /code "([^"]+)"/.exec(last?.content ?? '')?.[1];
      const args = named && code ? { code } : {};
      return { toolCall: { id: randomUUID().replaceAll('-', '').slice(0, 9), type: 'function', function: { name: tool.function.name, arguments: JSON.stringify(args) } }, usage };
    }
  }
  const content = answerText();
  return { content, usage: { ...usage, completion_tokens: settings.answerTokens } };
}

function finish(usage) {
  return { ...usage, total_tokens: usage.prompt_tokens + usage.completion_tokens };
}

async function completions(request, res) {
  const answer = choose(request);
  const id = `stub-${randomUUID()}`;
  const created = Math.floor(Date.now() / 1000);
  const model = request.model ?? 'stub';
  await sleep(settings.ttftMs);
  if (!request.stream) {
    const message = answer.toolCall ? { role: 'assistant', content: '', tool_calls: [answer.toolCall] } : { role: 'assistant', content: answer.content };
    res.writeHead(200, { 'content-type': 'application/json' });
    res.end(
      JSON.stringify({
        id,
        object: 'chat.completion',
        created,
        model,
        choices: [{ index: 0, message, finish_reason: answer.toolCall ? 'tool_calls' : 'stop' }],
        usage: finish(answer.usage),
      }),
    );
    return;
  }
  stats.streams++;
  res.writeHead(200, { 'content-type': 'text/event-stream', 'cache-control': 'no-cache' });
  const chunk = (delta, finishReason = null, usage) =>
    res.write(`data: ${JSON.stringify({ id, object: 'chat.completion.chunk', created, model, choices: [{ index: 0, delta, finish_reason: finishReason }], ...(usage ? { usage } : {}) })}\n\n`);
  if (answer.toolCall) {
    chunk({ role: 'assistant', content: '', tool_calls: [answer.toolCall] }, 'tool_calls', finish(answer.usage));
  } else {
    const words = answer.content.split(' ');
    const pause = 1000 / Math.max(1, settings.tokensPerSecond);
    for (let i = 0; i < words.length; i++) {
      chunk({ role: 'assistant', content: (i === 0 ? '' : ' ') + words[i] });
      if (res.destroyed) return;
      await sleep(pause);
    }
    chunk({ content: '' }, 'stop', finish(answer.usage));
  }
  res.end('data: [DONE]\n\n');
}

function body(req) {
  return new Promise((resolve, reject) => {
    const parts = [];
    req.on('data', (part) => parts.push(part));
    req.on('end', () => resolve(Buffer.concat(parts).toString('utf8')));
    req.on('error', reject);
  });
}

export function createStub() {
  return createServer(async (req, res) => {
    try {
      if (req.url === '/health') return res.end('ok');
      if (req.url === '/__stub/stats') {
        res.writeHead(200, { 'content-type': 'application/json' });
        return res.end(JSON.stringify({ settings, stats }));
      }
      if (req.url === '/__stub/config' && req.method === 'POST') {
        Object.assign(settings, JSON.parse((await body(req)) || '{}'));
        res.writeHead(200, { 'content-type': 'application/json' });
        return res.end(JSON.stringify(settings));
      }
      if (req.method === 'POST' && req.url.endsWith('/chat/completions')) {
        stats.requests++;
        const request = JSON.parse(await body(req));
        if (settings.down || Math.random() < settings.failureRate) {
          stats.failed++;
          res.writeHead(503, { 'content-type': 'application/json' });
          return res.end('{"message":"stub unavailable"}');
        }
        if (Math.random() < settings.rate429) {
          stats.rejected429++;
          res.writeHead(429, { 'content-type': 'application/json', 'retry-after': '1' });
          return res.end('{"message":"rate limited"}');
        }
        stats.active++;
        stats.maxActive = Math.max(stats.maxActive, stats.active);
        try {
          await completions(request, res);
        } finally {
          stats.active--;
        }
        return;
      }
      res.writeHead(404).end();
    } catch (error) {
      if (!res.headersSent) res.writeHead(500).end(String(error.message));
    }
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(env.AI_STUB_PORT ?? 8091);
  createStub().listen(port, () => console.log(`KI-Stub auf :${port}`, JSON.stringify(settings)));
}
