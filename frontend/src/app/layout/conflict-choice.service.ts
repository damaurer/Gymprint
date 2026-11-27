import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { CONFLICT_PRESENTERS } from '../core/offline/conflict-presenter';
import type { ConflictEntry } from '../core/offline/local-db';
import { SyncService } from '../core/offline/sync.service';
import { ConflictService, type ConflictVersion } from '../shared/ui/conflict/conflict';

/**
 * Öffnet das Konflikt-Sheet für einen gespeicherten Konflikt und löst ihn mit der Wahl (#50); Texte je Entität aus
 * `CONFLICT_PRESENTERS`. Statuszeile und Seiten mit eigenem Hinweis (z. B. offline angelegtes Gym, #82) nutzen ihn.
 */
@Injectable({ providedIn: 'root' })
export class ConflictChoiceService {
  private readonly sync = inject(SyncService);
  private readonly translate = inject(TranslateService);
  private readonly sheet = inject(ConflictService);
  private readonly presenters = inject(CONFLICT_PRESENTERS);

  /** Kurzbeschreibung eines Konflikts mit zwei Fassungen für Listen. */
  title(conflict: ConflictEntry): string {
    return this.presenter(conflict)?.title?.() ?? this.text('shell.sync.kind.conflict');
  }

  /** Wahl der Person; `undefined`, wenn sie ohne Wahl schließt (dann bleibt der Konflikt). */
  async choose(conflict: ConflictEntry): Promise<ConflictVersion | undefined> {
    const presenter = this.presenter(conflict);
    const fields = Object.keys(conflict.local ?? {})
      .filter((field) => !presenter?.hidden?.includes(field))
      .map((field) => ({
        label: presenter ? presenter.label(field) : field,
        local: (presenter?.display ?? display)(field, conflict.local?.[field]),
        server: (presenter?.display ?? display)(field, conflict.server?.[field]),
      }));
    const choice = await this.sheet.choose({
      title: this.title(conflict),
      message: presenter?.message?.() ?? this.text('shell.sync.conflictMessage'),
      fields,
      keep: presenter?.keep?.(),
    });
    if (choice) await this.sync.resolve(conflict.id, choice);
    return choice;
  }

  private presenter(conflict: ConflictEntry) {
    return this.presenters.find((item) => item.entity === conflict.entity);
  }

  private text(key: string): string {
    return this.translate.instant(key) as string;
  }
}

function display(_field: string, value: unknown): string {
  if (value === undefined || value === null || value === '') return '–';
  return typeof value === 'string' ? value : JSON.stringify(value);
}
