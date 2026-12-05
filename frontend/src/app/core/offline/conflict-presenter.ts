import { InjectionToken } from '@angular/core';

import { gymChangeConflictPresenter } from '../gyms/gym-change-conflict';
import { gymConflictPresenter } from '../gyms/gym-conflict';
import { planConflictPresenter } from '../plans/plan-conflict';

/**
 * Bereitet die Felder einer Entität für das Konflikt-Sheet auf (#58): Bezeichnung und lesbarer Wert statt
 * Feldname und JSON. Entitäten ohne eigenen Eintrag zeigen Feldname und Wert unverändert.
 */
export interface ConflictPresenter {
  readonly entity: string;
  label(field: string): string;
  display(field: string, value: unknown): string;
  /** Eigener Titel, Satz und Beschriftung der beiden Schaltflächen (z. B. Dublette eines offline angelegten Gyms). */
  readonly title?: () => string;
  readonly message?: () => string;
  readonly keep?: () => { readonly local: string; readonly server: string };
  /** Felder der Operation, die im Sheet nicht erscheinen (z. B. Koordinaten). */
  readonly hidden?: readonly string[];
}

export const CONFLICT_PRESENTERS = new InjectionToken<readonly ConflictPresenter[]>(
  'CONFLICT_PRESENTERS',
  {
    factory: () => [planConflictPresenter(), gymConflictPresenter(), gymChangeConflictPresenter()],
  },
);
