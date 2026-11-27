import { inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import type { ConflictPresenter } from '../offline/conflict-presenter';
import type { CommunityRule } from '../offline/sync-hooks';
import { GYM_CHANGE_ENTITY } from './gym-history';

/**
 * Rückgängig, dessen Wert sich inzwischen erneut geändert hat (#88, ADR 0061): „Trotzdem rückgängig machen“ sendet die
 * Operation mit `force` erneut, „Nicht rückgängig machen“ verwirft sie. Lokale Verweise gibt es keine.
 */
export const gymChangeCommunityRule: CommunityRule = {
  entity: GYM_CHANGE_ENTITY,
  insist: { force: true },
  tables: [],
  adopt: () => Promise.resolve(),
};

/**
 * Texte des Konflikt-Sheets aus der Statuszeile (Grundbestand `gym.revertConflict.*`); die Felder der Operation
 * (`action`, `force`) zeigt es nicht. Läuft im Injektionskontext (Fabrik von `CONFLICT_PRESENTERS`).
 */
export function gymChangeConflictPresenter(): ConflictPresenter {
  const translate = inject(TranslateService);
  const text = (key: string) => translate.instant(key) as string;
  return {
    entity: GYM_CHANGE_ENTITY,
    hidden: ['action', 'force'],
    label: (field) => field,
    display: (_field, value) => (value === undefined || value === null ? '–' : String(value)),
    title: () => text('gym.revertConflict.title'),
    message: () => text('gym.revertConflict.message'),
    keep: () => ({
      local: text('gym.revertConflict.local'),
      server: text('gym.revertConflict.server'),
    }),
  };
}
