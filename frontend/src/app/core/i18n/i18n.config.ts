import { EnvironmentProviders } from '@angular/core';
import { provideTranslateService } from '@ngx-translate/core';
import { provideTranslateHttpLoader } from '@ngx-translate/http-loader';

/** Unterstützte Sprachen; Deutsch ist Standard (NFA-08). */
export const LANGUAGES = ['de', 'en'] as const;
export type Language = (typeof LANGUAGES)[number];
export const DEFAULT_LANGUAGE: Language = 'de';

/** Wählt die Browsersprache, wenn sie unterstützt wird, sonst Deutsch. */
export function detectLanguage(browserLanguage: string | undefined): Language {
  const short = (browserLanguage ?? '').slice(0, 2).toLowerCase();
  return (LANGUAGES as readonly string[]).includes(short) ? (short as Language) : DEFAULT_LANGUAGE;
}

export function provideI18n(): EnvironmentProviders[] {
  return [
    provideTranslateService({
      loader: provideTranslateHttpLoader({ prefix: '/i18n/', suffix: '.json' }),
      fallbackLang: DEFAULT_LANGUAGE,
      lang: detectLanguage(globalThis.navigator?.language),
    }) as unknown as EnvironmentProviders,
  ];
}
