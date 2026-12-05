import { EnvironmentProviders, inject, provideAppInitializer } from '@angular/core';

import { SettingsService } from './settings.service';

/** Einstellungen aus dem Konto auf die Darstellung übertragen, sobald die lokale Datenbank offen ist (#51). */
export function provideSettings(): EnvironmentProviders {
  return provideAppInitializer(() => inject(SettingsService).start());
}
