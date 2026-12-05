/** Angemeldete Person, wie sie GET /api/account liefert. */
export interface Account {
  login: string;
  name: string | null;
  email: string | null;
  authorities: string[];
  /** Version der laufenden App; fehlt bei Builds ohne Maven. */
  appVersion: string | null;
}
