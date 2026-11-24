import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { CanMatchFn } from '@angular/router';
import { TranslateLoader, TranslateService, TranslationObject } from '@ngx-translate/core';
import { Observable, catchError, firstValueFrom, forkJoin, map, of } from 'rxjs';

/**
 * Übersetzungen je Fachbereich (#37): `public/i18n/<sprache>.json` enthält, was überall gebraucht
 * wird (Rahmen, Bausteine, Fehler), `public/i18n/<bereich>/<sprache>.json` den Rest eines Bereichs.
 * Ein Bereich lädt seine Datei mit dem ersten Aufruf (`withAreaTranslations` in der Route); danach
 * gehört sie zu jeder Sprache, auch bei späterem Sprachwechsel.
 */
@Injectable({ providedIn: 'root' })
export class AreaTranslationLoader implements TranslateLoader {
  private readonly http = inject(HttpClient);
  private readonly areas = new Set<string>();

  getTranslation(lang: string): Observable<TranslationObject> {
    return forkJoin([
      this.fetch(`/i18n/${lang}.json`),
      ...[...this.areas].map((area) => this.fetch(`/i18n/${area}/${lang}.json`)),
    ]).pipe(map((parts) => Object.assign({}, ...parts) as TranslationObject));
  }

  /** Lädt einen Bereich für alle schon geladenen Sprachen nach. */
  async register(area: string, translate: TranslateService): Promise<void> {
    if (this.areas.has(area)) return;
    this.areas.add(area);
    const languages = new Set(
      [translate.getCurrentLang(), ...translate.getLangs()].filter(Boolean),
    );
    await Promise.all(
      [...languages].map(async (lang) => {
        const data = await firstValueFrom(this.fetch(`/i18n/${area}/${lang}.json`));
        translate.setTranslation(lang, data, true);
      }),
    );
  }

  private fetch(url: string): Observable<TranslationObject> {
    // Fehlt eine Datei (z. B. offline ohne Cache), bleiben die Schlüssel sichtbar statt eines Absturzes.
    return this.http.get<TranslationObject>(url).pipe(catchError(() => of({})));
  }
}

/** Route lädt die Übersetzungen ihres Bereichs, bevor sie erscheint. */
export function withAreaTranslations(area: string): CanMatchFn {
  return async () => {
    const loader = inject(TranslateLoader);
    if (loader instanceof AreaTranslationLoader) {
      await loader.register(area, inject(TranslateService));
    }
    return true;
  };
}
