// Tests der Lasttest-Werkzeuge (#126) ohne Netz und ohne laufende App: node --test tools/loadtest/test
import assert from 'node:assert/strict';
import { createECDH } from 'node:crypto';
import { test } from 'node:test';

import { checks, format, markdown, window } from '../evaluate.mjs';
import { base32, totp, username, indexOf } from '../lib/accounts.mjs';
import { countRecords, EXERCISES, exportFor, profileOf } from '../lib/data.mjs';
import { decrypt, deviceKeys } from '../lib/push.mjs';
import { libraryId, rng, uuid } from '../lib/random.mjs';
import { rivalPairs } from '../lib/rivals.mjs';
import { sample } from '../stubs/ai-stub.mjs';
import { senderOf } from '../stubs/push-stub.mjs';

const NOW = Date.parse('2026-12-01T10:00:00Z');

test('Übungs-IDs wie UUID.nameUUIDFromBytes in Exercise.libraryId', () => {
  // Wert aus Java: UUID.nameUUIDFromBytes("gymprint:exercise:ex-bench-press".getBytes(UTF_8))
  assert.equal(libraryId('ex-bench-press'), '402dcaaf-8632-33ac-9f78-89883856a048');
});

test('Zufall mit Startwert ist wiederholbar und liefert gültige UUIDs', () => {
  const a = rng(126);
  const b = rng(126);
  const first = uuid(a);
  assert.equal(first, uuid(b));
  assert.match(first, /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
  assert.notEqual(uuid(a), first);
});

test('Testdaten: gleiche Eingabe ergibt dieselbe Datei, Format und Umfang passen', () => {
  const doc = exportFor(4, { now: NOW });
  assert.deepEqual(exportFor(4, { now: NOW }), doc);
  assert.equal(doc.format, 'gymprint-export');
  assert.equal(doc.schemaVersion, 1);
  assert.ok(doc.sections.nutrition, 'gerade Konten erfassen Ernährung');
  assert.equal(exportFor(3, { now: NOW }).sections.nutrition, undefined);
  const sessions = doc.sections.workouts.session;
  const { years, perWeek } = profileOf(4);
  assert.ok(sessions.length >= years * 52 * (perWeek - 1) && sessions.length <= years * 52 * (perWeek + 1), `${sessions.length} Einheiten`);
  const library = new Set(EXERCISES.map((e) => e.id));
  for (const session of sessions) for (const exercise of session.exercises) assert.ok(library.has(exercise.exerciseId));
  assert.ok(Date.parse(sessions.at(-1).endedAt) < NOW);
  assert.ok(countRecords(doc) > sessions.length);
});

test('Kontrahenten: Hubs mit Höchstzahl, Gegenseiten gleichmäßig verteilt', () => {
  const pairs = rivalPairs(500, { hubs: 20, perHub: 100 });
  assert.equal(pairs.length, 2000);
  const perHub = new Map();
  const perOther = new Map();
  for (const [hub, other] of pairs) {
    assert.ok(hub < 20 && other >= 20 && other < 500);
    perHub.set(hub, (perHub.get(hub) ?? 0) + 1);
    perOther.set(other, (perOther.get(other) ?? 0) + 1);
  }
  assert.ok([...perHub.values()].every((n) => n === 100));
  // Höchstens 10 Anzeigen je Stunde und Konto (ADR 0089)
  assert.ok(Math.max(...perOther.values()) <= 10);
  assert.equal(new Set(pairs.map((p) => p.join())).size, pairs.length);
  assert.deepEqual(rivalPairs(20, { hubs: 20, perHub: 100 }).length, 3 * 17);
});

test('Push: entschlüsselt den Testvektor aus RFC 8291', () => {
  const ecdh = createECDH('prime256v1');
  ecdh.setPrivateKey(Buffer.from('q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94', 'base64url'));
  const body = Buffer.from(
    'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN',
    'base64url',
  );
  const keys = { ecdh, publicKey: ecdh.getPublicKey(), auth: Buffer.from('BTBZMqHH6r4Tts7J_aSIgg', 'base64url') };
  assert.equal(decrypt(body, keys), 'When I grow up, I want to be a watermelon');
});

test('Push: Geräteschlüssel aus Startwert, Absender aus dem Namen des Testkontos', () => {
  assert.deepEqual(deviceKeys(126, 3).publicKey, deviceKeys(126, 3).publicKey);
  assert.notDeepEqual(deviceKeys(126, 3).publicKey, deviceKeys(126, 4).publicKey);
  assert.equal(deviceKeys(126, 3).auth.length, 16);
  assert.equal(username(3), 'last-0004');
  assert.equal(indexOf('last-0004'), 3);
  assert.equal(senderOf('Last 0004 hat ein Training begonnen'), 3);
  assert.equal(senderOf('Neue Bestleistung'), null);
});

test('TOTP nach RFC 6238 (SHA-1, Anhang B), sechsstellig', async () => {
  const secret = base32(Buffer.from('12345678901234567890'));
  assert.equal(secret, 'GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ');
  assert.equal(await totp(secret, 59_000), '287082');
  assert.equal(await totp(secret, 1_111_111_109_000), '081804');
});

test('KI-Stub: Beispiel zum Schema nutzt IDs aus dem Prompt, unterschiedliche Übungen je Tag', () => {
  const ids = ['11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222'];
  const schema = {
    type: 'object',
    properties: {
      planId: { type: 'string' },
      changes: {
        type: 'array',
        items: { type: 'object', properties: { day: { enum: ['a', 'b'] }, exerciseId: { enum: ['x', 'y', 'z'] }, sets: { type: 'integer', minimum: 1, maximum: 5 } } },
      },
    },
  };
  const value = sample(schema, schema, ids);
  assert.equal(value.planId, ids[0]);
  assert.equal(value.changes.length, 2);
  assert.deepEqual(value.changes.map((c) => c.day), ['a', 'b']);
  assert.notEqual(value.changes[0].exerciseId, value.changes[1].exerciseId);
  assert.equal(value.changes[0].sets, 3);
});

test('Auswertung: Prüfungen je Szenario, Zeitfenster und Bericht', () => {
  assert.equal(window(0, 30 * 60_000), '1800s');
  assert.equal(window(0, 1000), '60s');
  const ids = (scenario) => checks(scenario).map((c) => c.id);
  for (const scenario of ['mix', 'sync-storm', 'ai', 'rivals', 'nightly', 'dauerlauf']) {
    assert.ok(ids(scenario).includes('read-p95') && ids(scenario).includes('write-p95') && ids(scenario).includes('errors'));
  }
  assert.ok(ids('rivals').includes('rival-latency'));
  // Nachholen (#257): eigene Schwelle für ganze Seiten, nicht die Lese-Schwelle
  assert.ok(ids('nachholen').includes('catch-up-p95') && ids('nachholen').includes('errors') && !ids('nachholen').includes('read-p95'));
  assert.match(checks('nachholen')[0].query('60s'), /uri="\/api\/sync\/changes".*le=~"0\.3/);
  assert.ok(ids('dauerlauf').includes('heap-growth'));
  assert.throws(() => checks('unbekannt'));
  // SSE zählt nicht als Lesen
  assert.match(checks('mix')[0].query('60s'), /uri!~"\.\*\/events"/);
  assert.equal(format(0.9876, 'ratio'), '98.76 %');
  assert.equal(format(null, 'ms'), 'keine Daten');
  const text = markdown({
    scenario: 'mix',
    start: 0,
    end: 60_000,
    results: [
      { title: 'Lesen', value: 0.99, unit: 'ratio', status: 'bestanden' },
      { title: 'Langsamste', unit: 'ms', status: 'info', rows: [{ route: 'GET /api/dashboard', value: 42 }] },
    ],
  });
  assert.match(text, /\| Lesen \| 99\.00 % \| bestanden \|/);
  assert.match(text, /`GET \/api\/dashboard` \| 42 ms/);
});
