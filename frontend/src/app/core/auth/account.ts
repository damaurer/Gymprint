/** Angemeldete Person, wie sie GET /api/account liefert. */
export interface Account {
  login: string;
  name: string | null;
  email: string | null;
  authorities: string[];
}
