// Web Push für den Push-Stub (#126): Schlüssel der simulierten Geräte aus Startwert und Konto, damit Generator und
// Stub sie unabhängig voneinander kennen; Entschlüsseln nach RFC 8291 (aes128gcm), damit der Stub doppelte
// Mitteilungen am Inhalt erkennt.
import { createDecipheriv, createECDH, createHash, createHmac } from 'node:crypto';

/** Schlüssel des simulierten Geräts `device` von Konto `index`. */
export function deviceKeys(seed, index, device = 0) {
  const material = createHash('sha256').update(`gymprint-loadtest:${seed}:${index}:${device}`).digest();
  const ecdh = createECDH('prime256v1');
  ecdh.setPrivateKey(material);
  const auth = createHash('sha256').update(`gymprint-loadtest-auth:${seed}:${index}:${device}`).digest().subarray(0, 16);
  return { ecdh, publicKey: ecdh.getPublicKey(), auth };
}

export const b64url = (buffer) => Buffer.from(buffer).toString('base64url');

/** Endpoint des simulierten Geräts beim Stub; Konto und Gerät stehen im Pfad. */
export const endpoint = (stubUrl, index, device = 0) => `${stubUrl.replace(/\/$/, '')}/push/${index}/${device}`;

const hmac = (key, data) => createHmac('sha256', key).update(data).digest();

/** Entschlüsselt eine Nachricht mit Content-Encoding aes128gcm (ein Datensatz, wie ihn Gymprint sendet). */
export function decrypt(body, { ecdh, publicKey, auth }) {
  const salt = body.subarray(0, 16);
  const recordSize = body.readUInt32BE(16);
  const idLength = body[20];
  const serverKey = body.subarray(21, 21 + idLength);
  const ciphertext = body.subarray(21 + idLength);
  if (ciphertext.length > recordSize) throw new Error('mehr als ein Datensatz');
  const shared = ecdh.computeSecret(serverKey);
  const prkKey = hmac(auth, shared);
  const ikm = hmac(prkKey, Buffer.concat([Buffer.from('WebPush: info\0'), publicKey, serverKey, Buffer.from([1])]));
  const prk = hmac(salt, ikm);
  const cek = hmac(prk, Buffer.from('Content-Encoding: aes128gcm\0\x01')).subarray(0, 16);
  const nonce = hmac(prk, Buffer.from('Content-Encoding: nonce\0\x01')).subarray(0, 12);
  const decipher = createDecipheriv('aes-128-gcm', cek, nonce);
  decipher.setAuthTag(ciphertext.subarray(ciphertext.length - 16));
  const padded = Buffer.concat([decipher.update(ciphertext.subarray(0, ciphertext.length - 16)), decipher.final()]);
  let end = padded.length - 1;
  while (end >= 0 && padded[end] === 0) end--;
  if (padded[end] !== 2) throw new Error('Trennzeichen fehlt');
  return padded.subarray(0, end).toString('utf8');
}
