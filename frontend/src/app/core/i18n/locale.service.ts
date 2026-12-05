import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { DEFAULT_LANGUAGE, Language, LANGUAGES } from './i18n.config';

/**
 * Die aktuelle Sprache als Signal, für alles, was mit Intl formatiert (Zahlen, Daten, Wochentage).
 * Gesetzt wird sie nur über den PreferencesService.
 */
@Injectable({ providedIn: 'root' })
export class LocaleService {
  private readonly translate = inject(TranslateService);

  readonly language = toSignal(
    this.translate.onLangChange.pipe(map((event) => asLanguage(event.lang))),
    { initialValue: asLanguage(this.translate.getCurrentLang()) },
  );
}

export function asLanguage(value: string | null | undefined): Language {
  return (LANGUAGES as readonly string[]).includes(value ?? '')
    ? (value as Language)
    : DEFAULT_LANGUAGE;
}
