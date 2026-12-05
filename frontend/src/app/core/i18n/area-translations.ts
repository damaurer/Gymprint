import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { CanMatchFn } from '@angular/router';
import { TranslateLoader, TranslateService, TranslationObject } from '@ngx-translate/core';
import { Observable, catchError, finalize, firstValueFrom, forkJoin, map, of, tap } from 'rxjs';

/**
 * Übersetzungen je Fachbereich (#37): `public/i18n/<sprache>.json` enthält, was überall gebraucht
 * wird (Rahmen, Bausteine, Fehler), `public/i18n/<bereich>/<sprache>.json` den Rest eines Bereichs.
 * Ein Bereich lädt seine Datei mit dem ersten Aufruf (`withAreaTranslations` in der Route); danach
 * gehört sie zu jeder Sprache, auch bei späterem Sprachwechsel.
 *
 * ngx-translate ersetzt beim Eintreffen einer Sprache alles, was für sie schon gesetzt war. Meldet
 * sich ein Bereich, während die Sprache noch lädt (Direkteinstieg, Sprachwechsel), mischt
 * `getTranslation` deshalb beim Abschluss alle bis dahin geladenen Bereichstexte wieder ein.
 */
@Injectable({ providedIn: 'root' })
export class AreaTranslationLoader implements TranslateLoader {
  private readonly http = inject(HttpClient);
  /** Angemeldete Bereiche; das Versprechen erfüllt sich, sobald ihre Texte geladen sind. */
  private readonly areas = new Map<string, Promise<void>>();
  /** Geladene Bereichstexte je Sprache und Bereich. */
  private readonly loaded = new Map<string, Map<string, TranslationObject>>();
  /** Sprachen, deren Grunddatei gerade lädt. */
  private readonly pending = new Set<string>();

  getTranslation(lang: string): Observable<TranslationObject> {
    this.pending.add(lang);
    return forkJoin([
      this.fetch(`/i18n/${lang}.json`),
      ...[...this.areas.keys()].map((area) => this.fetchArea(area, lang)),
    ]).pipe(
      map((parts): TranslationObject => {
        const areas = [...(this.loaded.get(lang)?.values() ?? [])];
        return Object.assign({}, ...parts, ...areas);
      }),
      finalize(() => this.pending.delete(lang)),
    );
  }

  /** Lädt einen Bereich für alle geladenen und gerade ladenden Sprachen nach. */
  register(area: string, translate: TranslateService): Promise<void> {
    let registered = this.areas.get(area);
    if (!registered) {
      registered = this.load(area, translate);
      this.areas.set(area, registered);
    }
    return registered;
  }

  private async load(area: string, translate: TranslateService): Promise<void> {
    const languages = new Set(
      [
        translate.getCurrentLang(),
        translate.getFallbackLang(),
        ...translate.getLangs(),
        ...this.pending,
      ].filter((lang): lang is string => !!lang),
    );
    await Promise.all(
      [...languages].map(async (lang) => {
        const data = await firstValueFrom(this.fetchArea(area, lang));
        translate.setTranslation(lang, data, true);
      }),
    );
  }

  private fetchArea(area: string, lang: string): Observable<TranslationObject> {
    const cached = this.loaded.get(lang)?.get(area);
    if (cached) return of(cached);
    return this.fetch(`/i18n/${area}/${lang}.json`, (data) => {
      const areas = this.loaded.get(lang) ?? new Map<string, TranslationObject>();
      this.loaded.set(lang, areas.set(area, data));
    });
  }

  /**
   * Fehlt eine Datei (z. B. offline ohne Cache), bleiben die Schlüssel sichtbar statt eines Absturzes;
   * gemerkt wird nur Geladenes, damit der nächste Sprachwechsel es erneut versucht.
   */
  private fetch(
    url: string,
    remember?: (data: TranslationObject) => void,
  ): Observable<TranslationObject> {
    return this.http.get<TranslationObject>(url).pipe(
      tap((data) => remember?.(data)),
      catchError(() => of({})),
    );
  }
}

const AREA_GUARDS = new WeakMap<CanMatchFn, string>();

/** Route lädt die Übersetzungen ihres Bereichs, bevor sie erscheint. */
export function withAreaTranslations(area: string): CanMatchFn {
  const guard: CanMatchFn = async () => {
    await registerArea(area);
    return true;
  };
  AREA_GUARDS.set(guard, area);
  return guard;
}

/** Bereich eines Guards aus `withAreaTranslations`, sonst `undefined` (Vorwärmen beim Start, #258). */
export function areaOf(guard: unknown): string | undefined {
  return typeof guard === 'function' ? AREA_GUARDS.get(guard as CanMatchFn) : undefined;
}

/** Lädt die Texte eines Bereichs; nur im Injektionskontext. */
export function registerArea(area: string): Promise<void> {
  const loader = inject(TranslateLoader);
  return loader instanceof AreaTranslationLoader
    ? loader.register(area, inject(TranslateService))
    : Promise.resolve();
}
