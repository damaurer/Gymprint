import { join } from 'node:path';

/** Gespeicherte Anmeldung von `sportler1` (auth.setup.ts); liegt im Build-Ordner, nie im Repository. */
export const AUTH_FILE = join(__dirname, '../../target/e2e/.auth/sportler1.json');
