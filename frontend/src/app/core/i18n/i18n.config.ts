import { EnvironmentProviders } from '@angular/core';
import { TranslateLoader, provideTranslateService } from '@ngx-translate/core';

import { AreaTranslationLoader } from './area-translations';

/** Unterstützte Sprachen; Deutsch ist Standard (NFA-08). */
export const LANGUAGES = ['de', 'en'] as const;
export type Language = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Language = 'de';

/** Wählt die Browsersprache, wenn sie unterstützt wird, sonst Deutsch. */
export function detectLanguage(browserLanguage: string | undefined): Language {
  const short = (browserLanguage ?? '').slice(0, 2).toLowerCase();
  return (LANGUAGES as readonly string[]).includes(short) ? (short as Language) : DEFAULT_LANGUAGE;
}

/** Sprache setzt der PreferencesService beim Start (gespeicherte Wahl, sonst Browser). */
export function provideI18n(): EnvironmentProviders[] {
  return [
    provideTranslateService({
      loader: { provide: TranslateLoader, useExisting: AreaTranslationLoader },
      fallbackLang: DEFAULT_LANGUAGE,
    }) as unknown as EnvironmentProviders,
  ];
}
