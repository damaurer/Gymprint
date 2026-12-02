// Testkonten für Lasttests (#126): last-0001 … last-0500 im Realm von staging, alle mit demselben Passwort aus
// LOADTEST_PASSWORD (nie im Repository). Die Adresse endet auf .invalid (RFC 2606), damit nie eine E-Mail zugestellt wird.
import { Session } from './http.mjs';

export const PREFIX = 'last-';

export const username = (index) => `${PREFIX}${String(index + 1).padStart(4, '0')}`;

export const email = (index) => `${username(index)}@loadtest.invalid`;

/** Index aus dem Benutzernamen, -1 bei fremden Konten. */
export function indexOf(name) {
  const match = /^last-(\d{4})$/.exec(name ?? '');
  return match ? Number(match[1]) - 1 : -1;
}

/**
 * Zugang zur Admin-API von Keycloak: entweder ein Client mit Dienstkonto im Realm (KC_CLIENT_ID/KC_CLIENT_SECRET, Rolle
 * manage-users) oder lokal der Administrator des Master-Realms (KC_ADMIN_USER/KC_ADMIN_PASSWORD).
 */
export async function adminToken({ keycloak, realm, clientId, clientSecret, adminUser, adminPassword }) {
  const form = clientId
    ? { grant_type: 'client_credentials', client_id: clientId, client_secret: clientSecret }
    : { grant_type: 'password', client_id: 'admin-cli', username: adminUser, password: adminPassword };
  const tokenRealm = clientId ? realm : 'master';
  const response = await fetch(`${keycloak}/realms/${tokenRealm}/protocol/openid-connect/token`, {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams(form),
  });
  if (!response.ok) throw new Error(`Keycloak-Token: ${response.status}`);
  return (await response.json()).access_token;
}

/** Legt das Konto an; besteht es schon, setzt es nur das Passwort neu. */
export async function ensureAccount({ keycloak, realm }, token, index, password) {
  const headers = { authorization: `Bearer ${token}`, 'content-type': 'application/json' };
  const users = `${keycloak}/admin/realms/${realm}/users`;
  const user = {
    username: username(index),
    email: email(index),
    emailVerified: true,
    enabled: true,
    firstName: 'Last',
    lastName: String(index + 1).padStart(4, '0'),
    requiredActions: [],
    credentials: [{ type: 'password', value: password, temporary: false }],
  };
  const created = await fetch(users, { method: 'POST', headers, body: JSON.stringify(user) });
  if (created.status === 201) return 'created';
  if (created.status !== 409) throw new Error(`Konto ${user.username}: ${created.status}`);
  const found = await fetch(`${users}?exact=true&username=${encodeURIComponent(user.username)}`, { headers });
  const [existing] = await found.json();
  const reset = await fetch(`${users}/${existing.id}/reset-password`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(user.credentials[0]),
  });
  if (!reset.ok) throw new Error(`Passwort ${user.username}: ${reset.status}`);
  return 'exists';
}

const FORM_ACTION = /<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"|<form[^>]*action="([^"]+)"/;

/**
 * Anmeldung wie ein Browser ohne JavaScript über den Backend-for-Frontend (PKCE erzeugt die App): /oauth2/authorization,
 * Formular von Keycloak, Rückruf. Danach holt ein GET das CSRF-Cookie. Liefert die Sitzung mit SESSION und XSRF-TOKEN.
 */
export async function signIn(base, name, password) {
  const session = new Session(base);
  const page = await session.follow('/oauth2/authorization/keycloak');
  const html = await page.text();
  const match = FORM_ACTION.exec(html);
  if (!match) throw new Error(`${name}: kein Anmeldeformular (${page.status})`);
  const action = (match[1] ?? match[2]).replaceAll('&amp;', '&');
  const submitted = await session.raw(new URL(action, page.finalUrl), {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ username: name, password, credentialId: '' }),
  });
  if (submitted.status !== 302) throw new Error(`${name}: Anmeldung abgelehnt (${submitted.status})`);
  const back = await session.follow(new URL(submitted.headers.get('location'), page.finalUrl).toString());
  await back.arrayBuffer();
  if (!session.cookie('SESSION')) throw new Error(`${name}: keine Sitzung nach dem Rückruf`);
  // Das CSRF-Token entsteht beim ersten Lesen (csrf.spa()); jede API-Antwort setzt es
  await session.api('GET', '/api/account/consent');
  if (!session.cookie('XSRF-TOKEN')) throw new Error(`${name}: kein CSRF-Cookie`);
  return session;
}

/** Bestätigt die aktuellen Datenschutzhinweise, falls nötig (sonst 403 consent-required auf fast allen Endpunkten). */
export async function acceptPrivacyNotice(session) {
  const status = (await session.call('GET', '/api/account/consent')).json;
  if (status.required) await session.call('POST', '/api/account/consent', { noticeVersion: status.currentVersion });
}

const BASE32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';

/** Base32 ohne Auffüllung, wie Keycloak das Geheimnis für Authenticator-Apps anzeigt. */
export function base32(bytes) {
  let bits = '';
  for (const byte of bytes) bits += byte.toString(2).padStart(8, '0');
  return (bits.match(/.{1,5}/g) ?? []).map((chunk) => BASE32[parseInt(chunk.padEnd(5, '0'), 2)]).join('');
}

/** Einmalpasswort nach RFC 6238 (SHA-1, 6 Stellen, 30 s), wie Keycloak es für Administratoren verlangt. */
export async function totp(base32Secret, now = Date.now()) {
  const { createHmac } = await import('node:crypto');
  let bits = '';
  for (const char of base32Secret.replace(/[\s=]/g, '').toUpperCase()) bits += BASE32.indexOf(char).toString(2).padStart(5, '0');
  const key = Buffer.from(bits.match(/.{8}/g).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(now / 30_000)));
  const digest = createHmac('sha1', key).update(counter).digest();
  const offset = digest[digest.length - 1] & 0x0f;
  const code = (digest.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return String(code).padStart(6, '0');
}

/**
 * Anmeldung eines Administrators mit zweitem Faktor. `secret` ist das TOTP-Geheimnis (Base32). Verlangt Keycloak noch
 * die Einrichtung (nur lokal, frisches Konto), richtet die Funktion sie mit dem angezeigten Geheimnis ein und liefert
 * es in `session.totpSecret` zurück.
 */
export async function signInAdmin(base, name, password, secret) {
  const session = new Session(base);
  const page = await session.follow('/oauth2/authorization/keycloak');
  let html = await page.text();
  let url = page.finalUrl;
  let response = await submit(session, html, url, { username: name, password, credentialId: '' });
  let otpTried = false;
  for (let step = 0; step < 6; step++) {
    if (response.status === 302) {
      const next = new URL(response.headers.get('location'), url);
      if (next.origin === new URL(base).origin) break;
      const form = await session.follow(next.toString());
      html = await form.text();
      url = form.finalUrl;
    } else if (response.status === 200) {
      html = await response.text();
      // Keycloak nimmt denselben Code kein zweites Mal: auf das nächste Zeitfenster warten
      if (otpTried) await new Promise((resolve) => setTimeout(resolve, 30_000 - (Date.now() % 30_000) + 500));
    } else {
      break;
    }
    const configure = /name="totpSecret"[^>]*value="([^"]+)"/.exec(html) ?? /value="([^"]+)"[^>]*name="totpSecret"/.exec(html);
    if (configure) {
      // Das Formular trägt das Geheimnis als Text; Authenticator-Apps bekommen dessen Bytes in Base32
      session.totpSecret = base32(Buffer.from(configure[1], 'utf8'));
      response = await submit(session, html, url, { totp: await totp(session.totpSecret), totpSecret: configure[1], userLabel: 'Lasttest' });
      otpTried = true;
    } else if (/name="otp"/.test(html)) {
      if (!secret) throw new Error(`${name}: zweiter Faktor verlangt, LOADTEST_ADMIN_TOTP_SECRET fehlt`);
      response = await submit(session, html, url, { otp: await totp(secret) });
      otpTried = true;
    } else {
      throw new Error(`${name}: Anmeldung abgelehnt`);
    }
  }
  if (response.status !== 302) throw new Error(`${name}: Anmeldung abgelehnt (${response.status})`);
  const back = await session.follow(new URL(response.headers.get('location'), url).toString());
  await back.arrayBuffer();
  await session.api('GET', '/api/account/consent');
  if (!session.cookie('SESSION') || !session.cookie('XSRF-TOKEN')) throw new Error(`${name}: keine Sitzung`);
  return session;
}

async function submit(session, html, url, fields) {
  const match = /<form[^>]*action="([^"]+)"/.exec(html);
  if (!match) throw new Error('kein Formular');
  return session.raw(new URL(match[1].replaceAll('&amp;', '&'), url), {
    method: 'POST',
    headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams(fields),
  });
}
