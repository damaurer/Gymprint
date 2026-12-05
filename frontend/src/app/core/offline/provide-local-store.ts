import { EnvironmentProviders, effect, inject, provideAppInitializer } from '@angular/core';

import { AccountService } from '../auth/account.service';
import { LocalStore } from './local-store.service';

/**
 * Bindet die lokale Datenbank an die angemeldete Person (#49): Sobald `GET /api/account` sie liefert, öffnet
 * der Speicher ihre Datenbank (mit Migrationen). Lässt sich die Person nicht laden (offline gestartet, Server
 * gestört), öffnet er die Kopie der zuletzt angemeldeten Person, damit die App offline zuerst arbeitet. Ohne
 * Sitzung (401) ist keine offen.
 */
export function provideLocalStore(): EnvironmentProviders {
  return provideAppInitializer(() => {
    const store = inject(LocalStore);
    const account = inject(AccountService);
    effect(() => {
      const profileId = account.account()?.id ?? null;
      const opened =
        profileId === null && account.unverified() ? store.openLastUsed() : store.open(profileId);
      void opened.catch(() => undefined);
    });
  });
}
