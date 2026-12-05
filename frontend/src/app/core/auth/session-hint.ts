/**
 * Merker „auf diesem Gerät zuletzt angemeldet“ (#258). Er entscheidet nur, ob die App beim Start die Bausteine
 * angemeldeter Bildschirme schon vor der Prüfung der Sitzung lädt (`warmUpRoute`); über den Zugang entscheiden
 * weiter `signedInGuard` und der Server. Kein Personenbezug, nur ein Schalter.
 */
export const SESSION_HINT_KEY = 'gymprint.signedIn';

export function hasSessionHint(): boolean {
  try {
    return globalThis.localStorage.getItem(SESSION_HINT_KEY) === '1';
  } catch {
    return false;
  }
}

export function rememberSession(signedIn: boolean): void {
  try {
    if (signedIn) globalThis.localStorage.setItem(SESSION_HINT_KEY, '1');
    else globalThis.localStorage.removeItem(SESSION_HINT_KEY);
  } catch {
    // Ohne Speicher (privater Modus): ohne Vorladen
  }
}
