import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { PlanGroupType } from '../../core/plans/plan';
import { GROUP_TYPES, minMembers } from '../../core/plans/plan-groups';
import { Icon } from '../../shared/icon/icon';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface GroupTypeSheetData {
  /** Anzahl der Übungen, die gruppiert werden (beim Gruppieren) bzw. in der Gruppe sind. */
  readonly count: number;
  /** Aktuelle Art beim Ändern einer Gruppe. */
  readonly current?: PlanGroupType;
}

/**
 * Auswahl der Gruppenart (#61, FA-TYPE-10, FA-TYPE-11): Supersatz, Zirkel, AMRAP, EMOM je mit einem Satz Erklärung.
 * Supersatz und Zirkel brauchen mindestens zwei Übungen; sonst ist die Option gesperrt und sagt warum.
 */
@Component({
  selector: 'gp-group-type-sheet',
  imports: [Icon, TranslatePipe],
  template: `
    <h2 class="title">{{ 'plans.group.typeSheet.title' | translate }}</h2>
    <p class="lead">
      {{
        (data.count === 1 ? 'plans.group.typeSheet.leadOne' : 'plans.group.typeSheet.lead')
          | translate: { count: data.count }
      }}
    </p>
    <ul class="options" role="list">
      @for (type of types; track type) {
        <li>
          <button
            class="option"
            type="button"
            [class.current]="type === data.current"
            [attr.aria-current]="type === data.current ? 'true' : null"
            [attr.data-group-type]="type"
            [disabled]="data.count < minMembers(type)"
            (click)="choose(type)"
          >
            <span class="badge" aria-hidden="true">{{
              'plans.group.badge.' + type | translate
            }}</span>
            <span class="text">
              <span class="name">{{ 'plans.group.type.' + type | translate }}</span>
              <span class="hint">{{
                data.count < minMembers(type)
                  ? ('plans.group.typeSheet.needsTwo' | translate)
                  : ('plans.group.hint.' + type | translate)
              }}</span>
            </span>
            @if (type === data.current) {
              <gp-icon name="check" class="check" />
            }
          </button>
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
    .note {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .options {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .option {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      min-height: 64px;
      padding: var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      text-align: start;
      cursor: pointer;
    }

    .option:hover {
      background:
        linear-gradient(var(--gp-color-action-tint), var(--gp-color-action-tint)),
        var(--gp-color-surface-alt);
    }

    .option.current {
      border-color: var(--gp-color-action);
      box-shadow: var(--gp-glow-action-soft);
    }

    .badge {
      display: grid;
      flex: none;
      place-items: center;
      width: 44px;
      height: 44px;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      font-weight: 700;
    }

    .text {
      display: grid;
      flex: 1;
      gap: 2px;
    }

    .name {
      font: var(--gp-text-body);
      font-weight: 700;
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .option:disabled {
      color: var(--gp-color-text-secondary);
      cursor: not-allowed;
    }

    .option:disabled:hover {
      background: var(--gp-color-surface-alt);
    }

    .check {
      color: var(--gp-color-action-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GroupTypeSheet {
  protected readonly data = inject<GroupTypeSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<PlanGroupType>>(SheetRef);

  protected readonly types = GROUP_TYPES;
  protected readonly minMembers = minMembers;

  protected choose(type: PlanGroupType): void {
    if (this.data.count < minMembers(type)) return;
    this.ref.close(type);
  }
}
