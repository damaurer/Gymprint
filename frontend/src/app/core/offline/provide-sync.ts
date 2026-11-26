import { EnvironmentProviders, inject, provideAppInitializer } from '@angular/core';

import { SyncService } from './sync.service';

/** Startet den Abgleich mit dem Server (#50); er wartet selbst auf Anmeldung, Datenbank und Verbindung. */
export function provideSync(): EnvironmentProviders {
  return provideAppInitializer(() => inject(SyncService).start());
}
