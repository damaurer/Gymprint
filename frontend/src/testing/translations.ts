import { EnvironmentProviders, Provider, inject, provideAppInitializer } from '@angular/core';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';

import de from '../../public/i18n/de.json';

/** Echte deutsche Übersetzungen für Komponententests, ohne HTTP-Loader. */
export function provideTestTranslations(): (Provider | EnvironmentProviders)[] {
  return [
    provideTranslateService({ lang: 'de', fallbackLang: 'de' }),
    provideAppInitializer(() => {
      inject(TranslateService).setTranslation('de', de);
    }),
  ];
}
