import { ActivatedRouteSnapshot, Params } from '@angular/router';

import { IconName } from '../shared/icon/icon-names';

/** Angaben einer Route für den Rahmen (Route.data). */
export interface PageData {
  /** Übersetzungsschlüssel des Seitentitels; erscheint als h1 und im Fenstertitel. */
  readonly title?: string;
  /** Ziel des Zurück-Pfeils in der Kopfzeile; ohne Angabe steht dort das Logo. */
  readonly back?: string | ((params: Params) => string);
  /** Startseite: Logo mit Schriftzug statt Titel (der Titel bleibt für Screenreader). */
  readonly brand?: boolean;
  /** Symbol des Platzhalters, bis der Bereich umgesetzt ist. */
  readonly icon?: IconName;
}

export interface Page {
  readonly title: string;
  readonly back: string | null;
  readonly brand: boolean;
}

/** Liest die Angaben der tiefsten aktiven Route; Parameter aller Ebenen zählen. */
export function pageOf(root: ActivatedRouteSnapshot): Page {
  let route = root;
  let params: Params = { ...root.params };
  while (route.firstChild) {
    route = route.firstChild;
    params = { ...params, ...route.params };
  }
  const data = route.data as PageData;
  const back = typeof data.back === 'function' ? data.back(params) : (data.back ?? null);
  return { title: data.title ?? 'app.name', back, brand: data.brand ?? false };
}
