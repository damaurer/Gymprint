import { inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import type { ConflictPresenter } from '../offline/conflict-presenter';
import { GYM_ENTITY } from './gym';

/**
 * Offline angelegtes Gym, das es auf dem Server schon gibt (#82, FA-GYM-02): links die eigenen Angaben, rechts das
 * vorhandene Gym; „Vorhandenes Gym übernehmen“ oder „Trotzdem anlegen“. Texte im Grundbestand (`gym.*`), weil das
 * Sheet aus der Statuszeile kommt. Läuft im Injektionskontext (Fabrik von `CONFLICT_PRESENTERS`).
 */
export function gymConflictPresenter(): ConflictPresenter {
  const translate = inject(TranslateService);
  const text = (key: string) => translate.instant(key) as string;
  return {
    entity: GYM_ENTITY,
    hidden: ['latitude', 'longitude', 'timeZone', 'providerId', 'createDespiteDuplicates'],
    label: (field) => text(`gym.field.${field}`),
    display: (_field, value) =>
      value === undefined || value === null || value === '' ? '–' : String(value),
    title: () => text('gym.conflict.title'),
    message: () => text('gym.conflict.message'),
    keep: () => ({ local: text('gym.conflict.local'), server: text('gym.conflict.server') }),
  };
}
