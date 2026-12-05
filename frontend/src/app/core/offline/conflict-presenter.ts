import { InjectionToken } from '@angular/core';

import { planConflictPresenter } from '../plans/plan-conflict';

/**
 * Bereitet die Felder einer Entität für das Konflikt-Sheet auf (#58): Bezeichnung und lesbarer Wert statt
 * Feldname und JSON. Entitäten ohne eigenen Eintrag zeigen Feldname und Wert unverändert.
 */
export interface ConflictPresenter {
  readonly entity: string;
  label(field: string): string;
  display(field: string, value: unknown): string;
}

export const CONFLICT_PRESENTERS = new InjectionToken<readonly ConflictPresenter[]>(
  'CONFLICT_PRESENTERS',
  { factory: () => [planConflictPresenter()] },
);
