import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface GymMenuData {
  readonly name: string;
  /** Pflege erlaubt (aktives Gym): „Angaben ändern“ erscheint. */
  readonly editable: boolean;
  /** Verlauf steht schon daneben (Desktop): „Verlauf“ entfällt. */
  readonly historyShown: boolean;
  /** Homegym (#89): `owner` teilt und löscht, `member` kann aufhören mitzunutzen; Melden gibt es dort nicht. */
  readonly home?: 'owner' | 'member' | null;
}

/** Gewählte Aktion. */
export type GymMenuChoice = 'history' | 'edit' | 'report' | 'share' | 'delete' | 'leave';

/**
 * Menü der Kopfzeile der Gym-Seite (#88, docs/04 §5.18): „Verlauf“, „Angaben ändern“ und „Melden“; bei Homegyms
 * (#89) statt „Melden“ „Teilen“ und „Homegym löschen“ (Eigentümer) bzw. „Nicht mehr mitnutzen“. Als Sheet, ab
 * 900 px als Dialog; die Seite führt die Wahl aus.
 */
@Component({
  selector: 'gp-gym-menu',
  imports: [Icon, TranslatePipe],
  template: `
    <p class="eyebrow">{{ 'gyms.menu.label' | translate }}</p>
    <h2 class="title">{{ data.name }}</h2>
    <ul class="actions" role="list">
      @if (!data.historyShown) {
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-history"
            (click)="ref.close('history')"
          >
            <span class="icon"><gp-icon name="swap" /></span>
            {{ 'gyms.menu.history' | translate }}
          </button>
        </li>
      }
      @if (data.editable) {
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-edit"
            (click)="ref.close('edit')"
          >
            <span class="icon"><gp-icon name="edit" /></span>
            {{ 'gyms.menu.edit' | translate }}
          </button>
        </li>
      }
      @if (data.home === 'owner') {
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-share"
            (click)="ref.close('share')"
          >
            <span class="icon"><gp-icon name="share" /></span>
            {{ 'gyms.menu.share' | translate }}
          </button>
        </li>
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-delete"
            (click)="ref.close('delete')"
          >
            <span class="icon"><gp-icon name="trash" /></span>
            {{ 'gyms.menu.delete' | translate }}
          </button>
        </li>
      } @else if (data.home === 'member') {
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-leave"
            (click)="ref.close('leave')"
          >
            <span class="icon"><gp-icon name="close" /></span>
            {{ 'gyms.menu.leave' | translate }}
          </button>
        </li>
      } @else {
        <li>
          <button
            class="action"
            type="button"
            data-testid="gym-menu-report"
            (click)="ref.close('report')"
          >
            <span class="icon"><gp-icon name="flag" /></span>
            {{ 'gyms.menu.report' | translate }}
          </button>
        </li>
      }
    </ul>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-2);
    }

    .eyebrow {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .title {
      margin-bottom: var(--gp-space-2);
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .action {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 0;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      text-align: start;
      cursor: pointer;
    }

    .action:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .icon {
      display: grid;
      place-items: center;
      width: 32px;
      height: 32px;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-surface);
      --gp-icon-size: 18px;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymMenu {
  protected readonly data = inject<GymMenuData>(SHEET_DATA);
  protected readonly ref = inject<SheetRef<GymMenuChoice>>(SheetRef);
}
