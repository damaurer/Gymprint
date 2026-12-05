import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface GymCheckSheetData {
  /** Name des Gyms. */
  readonly gym: string;
  /** Nicht ausführbare Übungen mit ihrem Index im Training und dem besten ausführbaren Ersatz (falls einer da ist). */
  readonly items: readonly {
    readonly index: number;
    readonly name: string;
    readonly suggestion: string | null;
  }[];
}

/** „Ersetzen“ (öffnet die Vorschläge) oder „Trotzdem behalten“ für eine Übung. */
export interface GymCheckChoice {
  readonly index: number;
  readonly action: 'replace' | 'keep';
}

/**
 * „Ersatz ansehen“ (#86, `TrainingHinweis`, FA-GYM-27): je nicht ausführbarer Übung „Ersetzen“ (nur für heute, der
 * Plan bleibt unverändert) oder „Trotzdem behalten“.
 */
@Component({
  selector: 'gp-gym-check-sheet',
  imports: [Button, Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gym.check.sheetTitle' | translate }}</h2>
    <p class="lead">{{ 'gym.check.sheetLead' | translate: { gym: data.gym } }}</p>
    <ul class="items" role="list">
      @for (item of data.items; track item.index) {
        <li class="item" data-testid="gym-check-item">
          <p class="name">{{ item.name }}</p>
          <p class="hint">
            {{
              item.suggestion
                ? ('gym.check.suggestion' | translate: { name: item.suggestion })
                : ('gym.check.noSuggestion' | translate)
            }}
          </p>
          <div class="actions">
            <button
              gpButton="secondary"
              type="button"
              data-testid="gym-check-replace"
              [attr.aria-label]="'gym.check.replaceLabel' | translate: { name: item.name }"
              (click)="ref.close({ index: item.index, action: 'replace' })"
            >
              <gp-icon name="swap" />
              {{ 'gym.check.replace' | translate }}
            </button>
            <button
              gpButton="text"
              type="button"
              data-testid="gym-check-keep"
              [attr.aria-label]="'gym.check.keepLabel' | translate: { name: item.name }"
              (click)="ref.close({ index: item.index, action: 'keep' })"
            >
              {{ 'gym.check.keep' | translate }}
            </button>
          </div>
        </li>
      }
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead,
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .items {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
    }

    .name {
      margin: 0;
      font: var(--gp-text-body);
      font-weight: 600;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymCheckSheet {
  protected readonly ref = inject<SheetRef<GymCheckChoice>>(SheetRef);
  protected readonly data = inject<GymCheckSheetData>(SHEET_DATA);
}
