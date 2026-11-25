/**
 * CSRF-Schutz zusammen mit Spring Security (`csrf.spa()`, #42): Der Server legt das Token im Cookie
 * `XSRF-TOKEN` ab. Angular schickt es bei Aufrufen im Header mit; für Formular-POSTs (Abmelden) erwartet der
 * Server es im Feld `_csrf`, dort aber maskiert wie `XorCsrfTokenRequestAttributeHandler` (Schutz gegen BREACH).
 */
export const CSRF_COOKIE = 'XSRF-TOKEN';
export const CSRF_FIELD = '_csrf';

/** Liest das CSRF-Token aus dem Cookie; `null`, wenn der Server noch keins gesetzt hat. */
export function readCsrfCookie(cookies: string = document.cookie): string | null {
  for (const part of cookies.split(';')) {
    const [name, ...value] = part.trim().split('=');
    if (name === CSRF_COOKIE) return decodeURIComponent(value.join('='));
  }
  return null;
}

/**
 * Maskiert ein Token wie Spring Security: zufällige Bytes R gleicher Länge, dann Base64url von R ‖ (R XOR Token).
 * Jede Maskierung sieht anders aus, der Server rechnet das Token zurück.
 */
export function maskCsrfToken(token: string): string {
  const tokenBytes = new TextEncoder().encode(token);
  const randomBytes = crypto.getRandomValues(new Uint8Array(tokenBytes.length));
  const combined = new Uint8Array(tokenBytes.length * 2);
  combined.set(randomBytes, 0);
  tokenBytes.forEach((byte, i) => (combined[tokenBytes.length + i] = byte ^ randomBytes[i]));
  let binary = '';
  combined.forEach((byte) => (binary += String.fromCharCode(byte)));
  return btoa(binary).replaceAll('+', '-').replaceAll('/', '_');
}
