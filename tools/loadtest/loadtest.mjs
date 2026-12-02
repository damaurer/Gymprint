#!/usr/bin/env node
// Vorbereitung der Lasttests (#126, docs/betrieb/leistung.md, ADR 0099). Läuft auf der Maschine mit dem Lastgenerator,
// spricht nur über HTTPS mit Gymprint und Keycloak, braucht keinen Zugang zur Datenbank. Befehle:
//
//   accounts   Testkonten last-0001 … im Realm anlegen (Admin-API von Keycloak)
//   login      jedes Konto einmal anmelden, Datenschutzhinweise bestätigen; Sitzungen nach state/sessions.json
//   seed       Testdaten: Sicherung je Konto importieren, Gyms mit Geräten, Push-Abonnements beim Stub,
//              Kontrahenten bis zur Höchstzahl, aktive Programme über den KI-Stub (festgelegt durch LOADTEST_SEED)
//   cursors    Folge-Nummer je Konto auf den aktuellen Stand (vor jedem Lauf, außerhalb der Messung)
//   ai-config  Modellkonfiguration für den KI-Stub anlegen und aktivieren (Gymprint-Administrator)
//   cleanup    alle Testkonten über die Kontolöschung der App entfernen (löscht auch die Keycloak-Konten)
//   prepare    accounts, login, seed, cursors nacheinander
//
// Einstellungen über Umgebungsvariablen, siehe usage().
import { randomUUID } from 'node:crypto';
import { chmodSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { acceptPrivacyNotice, adminToken, ensureAccount, signIn, signInAdmin, username } from './lib/accounts.mjs';
import { EXERCISES, countRecords, exportFor } from './lib/data.mjs';
import { Session } from './lib/http.mjs';
import { pool } from './lib/pool.mjs';
import { b64url, deviceKeys, endpoint } from './lib/push.mjs';
import { int, rng, uuid } from './lib/random.mjs';
import { rivalPairs } from './lib/rivals.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const env = process.env;
const config = {
  url: env.GYMPRINT_URL ?? 'http://localhost:8080',
  accounts: Number(env.LOADTEST_ACCOUNTS ?? 500),
  seed: Number(env.LOADTEST_SEED ?? 126),
  concurrency: Number(env.LOADTEST_CONCURRENCY ?? 4),
  state: env.LOADTEST_STATE ?? join(HERE, 'state'),
  password: env.LOADTEST_PASSWORD,
  pushStub: env.LOADTEST_PUSH_STUB_URL,
  gyms: Number(env.LOADTEST_GYMS ?? 300),
  maxRivals: Number(env.LOADTEST_MAX_RIVALS ?? 100),
  rivalHubs: Number(env.LOADTEST_RIVAL_HUBS ?? 20),
  rivalConsentVersion: Number(env.LOADTEST_RIVAL_CONSENT_VERSION ?? 1),
  programs: env.LOADTEST_PROGRAMS !== 'false',
  keycloak: {
    keycloak: env.KC_URL ?? 'http://localhost:9080',
    realm: env.KC_REALM ?? 'gymprint',
    clientId: env.KC_CLIENT_ID,
    clientSecret: env.KC_CLIENT_SECRET,
    adminUser: env.KC_ADMIN_USER,
    adminPassword: env.KC_ADMIN_PASSWORD,
  },
  admin: { user: env.LOADTEST_ADMIN_USER, password: env.LOADTEST_ADMIN_PASSWORD, totp: env.LOADTEST_ADMIN_TOTP_SECRET },
  ai: {
    region: env.LOADTEST_AI_REGION ?? 'loadtest',
    keyRef: env.LOADTEST_AI_KEY_REF ?? 'GYMPRINT_AI_KEY_LOADTEST',
    concurrency: Number(env.LOADTEST_AI_CONCURRENCY ?? 8),
  },
};

const indexes = () => Array.from({ length: config.accounts }, (_, i) => i);
const log = (...args) => console.log(new Date().toISOString().slice(11, 19), ...args);
const sessionsFile = () => join(config.state, 'sessions.json');
const seedFile = () => join(config.state, 'seed.json');

function requirePassword() {
  if (!config.password) throw new Error('LOADTEST_PASSWORD fehlt');
}

function writeState(file, value) {
  mkdirSync(config.state, { recursive: true, mode: 0o700 });
  writeFileSync(file, JSON.stringify(value, null, 1));
  // Sitzungscookies sind Zugangsdaten
  chmodSync(file, 0o600);
}

function readJson(file, fallback) {
  return existsSync(file) ? JSON.parse(readFileSync(file, 'utf8')) : fallback;
}

function sessions() {
  const stored = readJson(sessionsFile(), null);
  if (!stored) throw new Error(`${sessionsFile()} fehlt, zuerst "login"`);
  return stored.slice(0, config.accounts).map((entry) => ({ ...entry, session: new Session(config.url, entry.cookies) }));
}

function report(name, errors, total) {
  log(`${name}: ${total - errors.length} von ${total} erfolgreich`);
  for (const { item, error } of errors.slice(0, 10)) log(`  ${typeof item === 'object' ? JSON.stringify(item).slice(0, 60) : item}: ${error.message}`);
  if (errors.length > 0) process.exitCode = 1;
}

async function accounts() {
  requirePassword();
  const token = await adminToken(config.keycloak);
  const counts = { created: 0, exists: 0 };
  const errors = await pool(indexes(), config.concurrency * 2, async (index) => {
    counts[await ensureAccount(config.keycloak, token, index, config.password)]++;
  });
  log(`Konten: ${counts.created} angelegt, ${counts.exists} vorhanden`);
  report('accounts', errors, config.accounts);
}

async function login() {
  requirePassword();
  const result = [];
  const errors = await pool(indexes(), config.concurrency * 2, async (index) => {
    const session = await signIn(config.url, username(index), config.password);
    await acceptPrivacyNotice(session);
    result[index] = { index, username: username(index), cookies: session.appCookies() };
  });
  writeState(sessionsFile(), result.filter(Boolean));
  report('login', errors, config.accounts);
}

/** Gerätedatensätze, die alle Test-Gyms und Homegyms nutzen; legt Konto 0 einmal an. */
async function equipmentModels(state, owner) {
  if (state.models?.length) return state.models;
  const types = ['eq-machine', 'eq-free-weight', 'eq-cable', 'eq-machine', 'eq-free-weight', 'eq-machine'];
  state.models = [];
  for (let i = 0; i < 12; i++) {
    const exercises = [EXERCISES[i % EXERCISES.length].id, EXERCISES[(i + 5) % EXERCISES.length].id];
    const created = await owner.call('POST', '/api/equipment-models', {
      name: `Lasttest Gerät ${String(i + 1).padStart(2, '0')}`,
      typeId: types[i % types.length],
      exerciseIds: exercises,
    });
    state.models.push(created.json.model?.id ?? created.json.id);
  }
  return state.models;
}

async function seed() {
  const all = sessions();
  const state = readJson(seedFile(), { imported: [], gyms: [], push: [], rivals: [] });
  const save = () => writeState(seedFile(), state);
  const models = await equipmentModels(state, all[0].session);
  save();

  // 1. Historie je Konto über den Import
  const imported = new Set(state.imported);
  let records = 0;
  const importErrors = await pool(all.filter((a) => !imported.has(a.index)), config.concurrency, async ({ index, session }) => {
    const doc = exportFor(index, { seed: config.seed, equipmentModels: models });
    await session.call('POST', '/api/account/import?includeSettings=false', JSON.stringify(doc));
    records += countRecords(doc);
    state.imported.push(index);
    if (state.imported.length % 10 === 0) {
      save();
      log(`Import: ${state.imported.length} von ${all.length} Konten`);
    }
  });
  save();
  log(`Import: ${records} Datensätze`);
  report('import', importErrors, all.length - imported.size);

  // 2. Öffentliche Gyms mit Geräten, reihum angelegt (Tageslimit der Gym-Pflege je Person)
  const random = rng(config.seed);
  const gymErrors = await pool(
    Array.from({ length: config.gyms }, (_, n) => n).filter((n) => !state.gyms[n]),
    config.concurrency,
    async (n) => {
      const { session } = all[n % all.length];
      const gym = await session.call('POST', '/api/gyms', {
        name: `Lasttest-Gym ${String(n + 1).padStart(3, '0')}`,
        city: ['Köln', 'Bonn', 'Düsseldorf'][n % 3],
        country: 'DE',
        latitude: 50.9 + (n % 30) * 0.004,
        longitude: 6.9 + Math.floor(n / 30) * 0.004,
        timeZone: 'Europe/Berlin',
        createDespiteDuplicates: true,
      });
      const operations = models.slice(0, int(random, 4, 10)).map((modelId) => ({
        idempotencyKey: uuid(random),
        entity: 'gym-equipment',
        id: uuid(random),
        op: 'COMMUNITY',
        patch: { action: 'adopt', gymId: gym.json.id, modelId, quantity: 1 },
        clientTs: new Date().toISOString(),
      }));
      await session.call('POST', '/api/sync/push', { operations });
      state.gyms[n] = gym.json.id;
    },
  );
  save();
  report('gyms', gymErrors, config.gyms);

  // 3. Push-Abonnement je Konto beim Stub (Schlüssel aus dem Startwert, der Stub kennt sie auch)
  if (config.pushStub) {
    const pushErrors = await pool(all, config.concurrency * 2, async ({ index, session }) => {
      const keys = deviceKeys(config.seed, index);
      await session.call('POST', '/api/push/subscriptions', {
        endpoint: endpoint(config.pushStub, index),
        keys: { p256dh: b64url(keys.publicKey), auth: b64url(keys.auth) },
        deviceLabel: 'Lasttest',
        platform: 'android',
        language: 'de',
      });
    });
    report('push', pushErrors, all.length);
  } else {
    log('push: LOADTEST_PUSH_STUB_URL fehlt, keine Abonnements');
  }

  // 4. Kontrahenten: Einwilligung, dann je Paar Anzeige, Einlösen, beidseitige Bestätigung (wie zwei Personen)
  const pairs = rivalPairs(all.length, { hubs: config.rivalHubs, perHub: config.maxRivals });
  const involved = [...new Set(pairs.flat())];
  const consentErrors = await pool(involved, config.concurrency * 2, async (index) => {
    await all[index].session.call('POST', '/api/rivals/consent', { version: config.rivalConsentVersion, shareValues: true });
  });
  report('rival-consent', consentErrors, involved.length);
  const done = new Set(state.rivals.map((pair) => pair.join(':')));
  // Je Hub nacheinander (Einlösen ist je Person begrenzt), Hubs parallel
  const byHub = Map.groupBy(pairs.filter((pair) => !done.has(pair.join(':'))), ([hub]) => hub);
  let connected = 0;
  const rivalErrors = await pool([...byHub.values()], config.concurrency * 2, async (list) => {
    for (const [hub, other] of list) {
      const shower = all[other].session;
      const scanner = all[hub].session;
      const display = await shower.call('POST', '/api/rivals/pairing/displays');
      const redeemed = await scanner.api('POST', '/api/rivals/pairing/redeem', { token: display.json.token });
      if (redeemed.status === 409 && /already-connected/.test(redeemed.text)) {
        await shower.api('DELETE', `/api/rivals/pairing/displays/${display.json.displayId}`);
      } else {
        if (redeemed.status !== 200) throw new Error(`redeem ${hub}/${other}: ${redeemed.status} ${redeemed.text.slice(0, 80)}`);
        const pairing = redeemed.json.pairingId;
        await scanner.call('POST', `/api/rivals/pairing/${pairing}/confirm`);
        await shower.call('POST', `/api/rivals/pairing/${pairing}/confirm`);
        connected++;
      }
      state.rivals.push([hub, other]);
      if (state.rivals.length % 50 === 0) save();
    }
  });
  save();
  log(`Kontrahenten: ${connected} neue Verbindungen, ${state.rivals.length} von ${pairs.length} Paaren erledigt`);
  report('rivals', rivalErrors, byHub.size);

  // 5. Aktive Programme (für den Nachtlauf, TNFA-11): Erstvorschlag über den KI-Stub anfordern und annehmen.
  //    Braucht die Modellkonfiguration aus `ai-config`; ohne sie übersprungen.
  if (config.programs) {
    const withProgram = new Set(state.programs ?? []);
    const programErrors = await pool(all.filter((a) => !withProgram.has(a.index)), config.concurrency * 2, async ({ index, session }) => {
      let since = 0;
      for (let more = true; more; ) {
        const page = (await session.call('GET', `/api/sync/changes?since=${since}&limit=1000`)).json;
        since = page.next;
        more = page.more;
      }
      const requested = await session.call('POST', '/api/program/proposals', { source: 'initial', withoutGym: true });
      const proposalId = requested.json.proposalId;
      for (let attempt = 0; attempt < 60; attempt++) {
        await new Promise((resolve) => setTimeout(resolve, 2000));
        const changes = await session.call('GET', `/api/sync/changes?since=${since}&limit=1000`);
        const proposal = changes.json.changes.filter((c) => c.entity === 'plan-proposal' && c.id === proposalId).at(-1);
        const status = proposal?.data?.status;
        if (status === 'open') {
          await session.call('POST', `/api/program/proposals/${proposalId}/accept`, {});
          (state.programs ??= []).push(index);
          return;
        }
        if (status && status !== 'generating') throw new Error(`Vorschlag ${status}`);
      }
      throw new Error('Vorschlag nicht rechtzeitig fertig');
    });
    save();
    report('programs', programErrors, all.length - withProgram.size);
  }

  writeState(join(config.state, 'fixtures.json'), {
    seed: config.seed,
    exercises: EXERCISES.map(({ id, name }) => ({ id, name })),
    gyms: state.gyms.filter(Boolean),
    rivalHubs: [...byHub.keys(), ...new Set(state.rivals.map(([hub]) => hub))].filter((v, i, a) => a.indexOf(v) === i),
  });
}

async function aiConfig() {
  if (!config.admin.user || !config.admin.password) throw new Error('LOADTEST_ADMIN_USER und LOADTEST_ADMIN_PASSWORD fehlen');
  const totpFile = join(config.state, 'admin-totp.json');
  const admin = await signInAdmin(config.url, config.admin.user, config.admin.password, config.admin.totp ?? readJson(totpFile, {}).secret);
  // Nur lokal: frisch eingerichteter zweiter Faktor, für den nächsten Aufruf in der Ablage (nie im Repository)
  if (admin.totpSecret) writeState(totpFile, { secret: admin.totpSecret });
  await acceptPrivacyNotice(admin);
  const fields = {
    provider: 'mistral',
    model: 'mistral-small-latest',
    apiKeyRef: config.ai.keyRef,
    region: config.ai.region,
    contextWindow: 32000,
    temperature: 0.3,
    maxIterations: 6,
    dailyQuota: 1000,
    concurrency: config.ai.concurrency,
    debugAllowed: false,
  };
  const created = await admin.call('POST', '/api/admin/ai/configs', { purpose: 'chat', config: fields });
  // Aktivieren nur nach bestandenem Verbindungstest (ADR 0069)
  const tested = await admin.call('POST', `/api/admin/ai/configs/${created.json.id}/test`, { version: created.json.version });
  if (!tested.json.passed) throw new Error(`Verbindungstest: ${JSON.stringify(tested.json.checks)}`);
  await admin.call('POST', `/api/admin/ai/configs/${created.json.id}/activate`, { version: tested.json.config.version });
  log(`KI-Stub aktiv: Konfiguration ${created.json.id}, Parallelität ${config.ai.concurrency}`);
}

/**
 * Folge-Nummern je Konto auf den aktuellen Stand bringen (state/cursors.json) und laufende Trainings aus abgebrochenen
 * Läufen beenden. Läuft vor jedem k6-Lauf außerhalb des gemessenen Zeitfensters: Ein Gerät liest im Betrieb nie die
 * ganze Änderungsfolge, sondern nur, was seit dem letzten Abgleich dazukam.
 */
async function cursors() {
  const all = sessions();
  const stored = readJson(join(config.state, 'cursors.json'), {});
  let ended = 0;
  const errors = await pool(all, config.concurrency * 2, async ({ index, session }) => {
    let since = stored[index] ?? 0;
    const open = new Set();
    for (let more = true; more; ) {
      const page = (await session.call('GET', `/api/sync/changes?since=${since}&limit=1000`)).json;
      for (const change of page.changes) {
        if (change.entity !== 'active-workout') continue;
        if (change.kind === 'DELETED') open.delete(change.id);
        else open.add(change.id);
      }
      since = page.next;
      more = page.more;
    }
    if (open.size > 0) {
      const operations = [...open].map((id) => ({ idempotencyKey: randomUUID(), entity: 'active-workout', id, op: 'DELETE', clientTs: new Date().toISOString() }));
      await session.call('POST', '/api/sync/push', { operations });
      ended += open.size;
      since = (await session.call('GET', `/api/sync/changes?since=${since}&limit=1000`)).json.next;
    }
    stored[index] = since;
  });
  writeState(join(config.state, 'cursors.json'), stored);
  log(`Laufende Trainings beendet: ${ended}`);
  report('cursors', errors, all.length);
}

async function cleanup() {
  const all = sessions();
  const errors = await pool(all, config.concurrency * 2, async ({ session, username: name }) => {
    const result = await session.api('DELETE', '/api/account');
    if (![204, 401].includes(result.status)) throw new Error(`${name}: ${result.status}`);
  });
  report('cleanup', errors, all.length);
  if (errors.length === 0) writeState(sessionsFile(), []);
}

function usage() {
  console.log(`Aufruf: node tools/loadtest/loadtest.mjs <accounts|login|seed|cursors|ai-config|cleanup|prepare>

GYMPRINT_URL               Adresse der App (Standard http://localhost:8080)
LOADTEST_ACCOUNTS          Zahl der Testkonten (500)
LOADTEST_PASSWORD          Passwort aller Testkonten (Pflicht für accounts und login)
LOADTEST_SEED              Startwert der Testdaten (126)
LOADTEST_CONCURRENCY       parallele Importe (4)
LOADTEST_PUSH_STUB_URL     Push-Stub, wie ihn der Server erreicht (z. B. http://loadtest-push:8092)
LOADTEST_GYMS              öffentliche Gyms (300)
LOADTEST_PROGRAMS          aktive Programme über den KI-Stub anlegen (true; vorher ai-config)
LOADTEST_RIVAL_HUBS / LOADTEST_MAX_RIVALS   Personen mit vielen Kontrahenten (20) und deren Zahl (100)
KC_URL, KC_REALM           Keycloak (http://localhost:9080, gymprint)
KC_CLIENT_ID/KC_CLIENT_SECRET oder KC_ADMIN_USER/KC_ADMIN_PASSWORD   Zugang zur Admin-API
LOADTEST_ADMIN_USER/LOADTEST_ADMIN_PASSWORD/LOADTEST_ADMIN_TOTP_SECRET  Gymprint-Administrator für ai-config
LOADTEST_STATE             Ablage für Sitzungen und Fortschritt (tools/loadtest/state, nicht im Repository)`);
}

const commands = {
  accounts,
  login,
  seed,
  'ai-config': aiConfig,
  cursors,
  cleanup,
  prepare: async () => {
    await accounts();
    await login();
    await seed();
    await cursors();
  },
};

const command = commands[process.argv[2]];
if (!command) {
  usage();
  process.exit(2);
}
command().catch((error) => {
  console.error(error.message);
  process.exit(1);
});

