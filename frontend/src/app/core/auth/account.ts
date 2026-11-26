/** Angemeldete Person, wie sie GET /api/account liefert (#43). */
export interface Account {
  /** Profil-ID: Eigentümer aller Daten der Person. */
  id: string;
  /** Benutzername in Keycloak. */
  login: string;
  name: string | null;
  email: string | null;
  /** Sprache aus Keycloak (BCP 47, z. B. `de`); `null`, solange die Person keine gewählt hat. */
  language: string | null;
  /** IANA-Zeitzone für Tagesgrenzen; setzt das Gerät bei der ersten Anmeldung. */
  timeZone: string | null;
  authorities: string[];
  /** Version der laufenden App; fehlt bei Builds ohne Maven. */
  appVersion: string | null;
  /** Links der Einstellungen (#51): Kontoseite von Keycloak, Feedback (fehlt, wenn nicht eingerichtet). */
  links?: { account: string; feedback: string | null };
}
