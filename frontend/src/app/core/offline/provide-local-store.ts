import { EnvironmentProviders, effect, inject, provideAppInitializer } from '@angular/core';

import { AccountService } from '../auth/account.service';
import { LocalStore } from './local-store.service';

/**
 * Bindet die lokale Datenbank an die angemeldete Person (#49): Sobald `GET /api/account` sie liefert, öffnet
 * der Speicher ihre Datenbank (mit Migrationen); ohne Person ist keine offen.
 */
export function provideLocalStore(): EnvironmentProviders {
  return provideAppInitializer(() => {
    const store = inject(LocalStore);
    const account = inject(AccountService);
    effect(() => {
      const profileId = account.account()?.id ?? null;
      void store.open(profileId).catch(() => undefined);
    });
  });
}
