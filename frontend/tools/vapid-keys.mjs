#!/usr/bin/env node
/**
 * Erzeugt ein VAPID-Schlüsselpaar für Web Push (#91, ADR 0064) mit WebCrypto (P-256) und gibt es als
 * Umgebungsvariablen aus: öffentlicher Schlüssel als unkomprimierter Punkt, privater als Skalar `d`, beide Base64url.
 * Die Werte gehören in den Geheimnisspeicher, nie ins Repository.
 *
 *   node frontend/tools/vapid-keys.mjs
 */
import { webcrypto } from 'node:crypto';

const { subtle } = webcrypto;
const pair = await subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, [
  'sign',
  'verify',
]);
const publicKey = Buffer.from(await subtle.exportKey('raw', pair.publicKey)).toString('base64url');
const { d } = await subtle.exportKey('jwk', pair.privateKey);

process.stdout.write(`GYMPRINT_VAPID_PUBLIC_KEY=${publicKey}\nGYMPRINT_VAPID_PRIVATE_KEY=${d}\n`);
