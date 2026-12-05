#!/usr/bin/env node
// Push-Stub für Lasttests (#126, ADR 0099): nimmt Web-Push-Nachrichten an wie ein Push-Dienst (201), hält den
// Empfangszeitpunkt fest und entschlüsselt die Nutzlast mit den Geräteschlüsseln aus dem Startwert (lib/push.mjs).
//
//   POST /push/<konto>/<gerät>   Nachricht empfangen
//   POST /__stub/mark            {"sender": 3, "at": 1733160000000}: Zeitpunkt, zu dem Konto 3 ein Training begann
//   GET  /__stub/report          Mitteilungen mit Absender, Laufzeit (Empfang minus Marke) und Dubletten
//   POST /__stub/reset           alles vergessen
//
// Den Absender erkennt der Stub am Namen der Testkonten im Text („Last 0004“ = Konto 3).
import { createServer } from 'node:http';

import { decrypt, deviceKeys } from '../lib/push.mjs';

const seed = Number(process.env.LOADTEST_SEED ?? 126);
let receipts = [];
let marks = new Map();
const keys = new Map();

function keysOf(index, device) {
  const key = `${index}/${device}`;
  if (!keys.has(key)) keys.set(key, deviceKeys(seed, index, device));
  return keys.get(key);
}

export function senderOf(text) {
  const match = /Last (\d{4})/.exec(text);
  return match ? Number(match[1]) - 1 : null;
}

export function report() {
  const seen = new Map();
  let duplicates = 0;
  const messages = receipts.map((receipt) => {
    const key = `${receipt.recipient}|${receipt.tag ?? ''}|${receipt.url}|${receipt.title}|${receipt.body}`;
    const duplicate = seen.has(key);
    if (duplicate) duplicates++;
    seen.set(key, true);
    const mark = receipt.sender === null ? undefined : marks.get(receipt.sender);
    return { recipient: receipt.recipient, sender: receipt.sender, latencyMs: mark === undefined ? null : receipt.at - mark, duplicate };
  });
  return { received: receipts.length, undecryptable: receipts.filter((r) => r.error).length, duplicates, messages };
}

function body(req) {
  return new Promise((resolve, reject) => {
    const parts = [];
    req.on('data', (part) => parts.push(part));
    req.on('end', () => resolve(Buffer.concat(parts)));
    req.on('error', reject);
  });
}

export function createStub() {
  return createServer(async (req, res) => {
    const json = (status, value) => {
      res.writeHead(status, { 'content-type': 'application/json' });
      res.end(JSON.stringify(value));
    };
    try {
      const push = /^\/push\/(\d+)\/(\d+)$/.exec(req.url);
      if (push && req.method === 'POST') {
        const at = Date.now();
        const payload = await body(req);
        const [recipient, device] = [Number(push[1]), Number(push[2])];
        const receipt = { recipient, at, sender: null, url: '', title: '', body: '' };
        try {
          const message = JSON.parse(decrypt(payload, keysOf(recipient, device)));
          Object.assign(receipt, { title: message.title ?? '', body: message.body ?? '', url: message.url ?? '', tag: message.tag });
          receipt.sender = senderOf(`${receipt.title} ${receipt.body}`);
        } catch (error) {
          receipt.error = error.message;
        }
        receipts.push(receipt);
        res.writeHead(201, { location: `/message/${receipts.length}` });
        return res.end();
      }
      if (req.url === '/health') return res.end('ok');
      if (req.url === '/__stub/mark' && req.method === 'POST') {
        const { sender, at } = JSON.parse((await body(req)).toString() || '{}');
        marks.set(Number(sender), Number(at ?? Date.now()));
        return json(200, { marks: marks.size });
      }
      if (req.url === '/__stub/report') return json(200, report());
      if (req.url === '/__stub/reset' && req.method === 'POST') {
        receipts = [];
        marks = new Map();
        return json(200, { reset: true });
      }
      res.writeHead(404).end();
    } catch (error) {
      if (!res.headersSent) json(500, { error: error.message });
    }
  });
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const port = Number(process.env.PUSH_STUB_PORT ?? 8092);
  createStub().listen(port, () => console.log(`Push-Stub auf :${port}`));
}
