import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Segmented, type SegmentOption } from '../../shared/ui/form/segmented';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Ein Tag der laufenden Woche als Ziel. */
export interface MoveTarget {
  readonly date: string;
  /** Kurzer Wochentag, z. B. „Do“ */
  readonly short: string;
  /** Trainingstag, der dort schon liegt (dann wird getauscht) */
  readonly occupant: string | null;
}

export interface MoveSheetData {
  readonly label: string;
  /** Aktueller Tag dieser Woche; `null` ohne Tag oder ausgelassen */
  readonly current: string | null;
  /** Geplanter Tag ohne Verschiebung */
  readonly original: string | null;
  readonly skipped: boolean;
  readonly targets: readonly MoveTarget[];
}

export type MoveChoice =
  | { readonly action: 'week' | 'forever'; readonly target: string }
  | { readonly action: 'skip' | 'unskip' | 'reset' };

/**
 * Verschieben eines Trainingstags (#106, FA-DAY-02/03, docs/04 §5.15): Zieltag der Woche und „Nur diese Woche“ oder
 * „Dauerhaft“; liegt dort schon ein Trainingstag, tauschen beide. Dazu Auslassen nur in dieser Woche und zurück auf
 * den geplanten Tag.
 */
@Component({
  selector: 'gp-program-move-sheet',
  imports: [Button, Segmented, TranslatePipe],
  template: `
    <div class="form">
      <h2 class="title">{{ 'program.move.title' | translate: { label: data.label } }}</h2>
      <gp-segmented
        data-testid="program-move-target"
        [label]="'program.move.target' | translate"
        [options]="targetOptions"
        [(value)]="target"
      />
      @if (swapWith(); as other) {
        <p class="hint" data-testid="program-move-swap">
          {{ 'program.move.swap' | translate: { label: other } }}
        </p>
      }
      <gp-segmented
        data-testid="program-move-scope"
        [label]="'program.move.scope' | translate"
        [options]="scopeOptions"
        [(value)]="scope"
      />
      <p class="hint">
        {{
          (scope() === 'forever' ? 'program.move.foreverHint' : 'program.move.weekHint') | translate
        }}
      </p>
      <button
        gpButton
        type="button"
        data-testid="program-move-save"
        [disabled]="!target() || (scope() === 'week' && target() === data.current)"
        (click)="save()"
      >
        {{ 'program.move.save' | translate }}
      </button>
      @if (data.skipped) {
        <button
          gpButton="secondary"
          type="button"
          data-testid="program-move-unskip"
          (click)="close({ action: 'unskip' })"
        >
          {{ 'program.move.unskip' | translate }}
        </button>
      } @else {
        @if (data.current !== data.original && data.original) {
          <button
            gpButton="secondary"
            type="button"
            data-testid="program-move-reset"
            (click)="close({ action: 'reset' })"
          >
            {{ 'program.move.reset' | translate }}
          </button>
        }
        <button
          gpButton="text"
          type="button"
          data-testid="program-move-skip"
          (click)="close({ action: 'skip' })"
        >
          {{ 'program.move.skip' | translate }}
        </button>
      }
    </div>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-3);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .hint {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProgramMoveSheet {
  protected readonly data = inject<MoveSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<MoveChoice>>(SheetRef);
  private readonly translate = inject(TranslateService);

  protected readonly target = signal<string | null>(this.data.current);
  protected readonly scope = signal<string | null>('week');

  protected readonly targetOptions: readonly SegmentOption[] = this.data.targets.map((t) => ({
    value: t.date,
    label: t.short,
  }));

  protected readonly scopeOptions: readonly SegmentOption[] = [
    { value: 'week', label: this.translate.instant('program.move.week') as string },
    { value: 'forever', label: this.translate.instant('program.move.forever') as string },
  ];

  protected readonly swapWith = computed(() => {
    const target = this.data.targets.find((t) => t.date === this.target());
    return target?.occupant && target.date !== this.data.current ? target.occupant : null;
  });

  protected save(): void {
    const target = this.target();
    if (!target) return;
    this.close({ action: this.scope() === 'forever' ? 'forever' : 'week', target });
  }

  protected close(choice: MoveChoice): void {
    this.ref.close(choice);
  }
}
