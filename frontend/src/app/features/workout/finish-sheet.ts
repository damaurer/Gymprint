import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { WorkoutSummary } from '../../core/workout/workout';
import { Button } from '../../shared/ui/button/button';
import { Switch } from '../../shared/ui/form/switch';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface FinishSheetData {
  /** Zusammenfassung mit Ende jetzt. */
  readonly summary: WorkoutSummary;
  /** Vergessenes Ende (FA-RES-01): Ende nach der letzten Eingabe (ISO 8601) und die Zusammenfassung damit. */
  readonly correction: { readonly endedAt: string; readonly summary: WorkoutSummary } | null;
}

export type FinishChoice =
  { readonly action: 'save'; readonly correctedEnd?: string } | { readonly action: 'discard' };

/**
 * „Training beenden“ (Artboard `TrainingBeenden`, docs/04 §5.7 Punkt 7, FA-WORK-09): Zusammenfassung mit Zeit,
 * Sätzen und Volumen, aktive Zeit und Pausenzeit (FR-28), noch offene Sätze; „Training speichern“, „Weitertrainieren“
 * (schließt nur) und „Training abbrechen“ (die Seite fragt danach mit Warnung). Liegt die letzte Eingabe mehr als
 * 30 Minuten zurück, schlägt das Sheet das Ende nach der letzten Eingabe vor (FA-RES-01), vorausgewählt.
 */
@Component({
  selector: 'gp-finish-sheet',
  imports: [Button, Switch, TranslatePipe],
  template: `
    <h2 class="title">{{ 'workout.finishSheet.title' | translate }}</h2>
    <dl class="stats">
      <div class="stat">
        <dt>{{ 'workout.finishSheet.time' | translate }}</dt>
        <dd class="gp-num" data-testid="summary-time">
          {{ format.clock(summary().durationSeconds) }}
        </dd>
      </div>
      <div class="stat">
        <dt>{{ 'workout.finishSheet.sets' | translate }}</dt>
        <dd class="gp-num" data-testid="summary-sets">{{ format.number(summary().sets) }}</dd>
      </div>
      <div class="stat">
        <dt>{{ 'workout.finishSheet.volume' | translate }}</dt>
        <dd class="gp-num" data-testid="summary-volume">{{ format.weight(summary().volumeKg) }}</dd>
      </div>
    </dl>
    <p class="times gp-num" data-testid="summary-times">
      {{
        'workout.finishSheet.times'
          | translate
            : {
                active: format.duration(summary().activeSeconds),
                pause: format.duration(summary().pauseSeconds),
              }
      }}
    </p>
    @if (summary().openSets > 0) {
      <p class="open" data-testid="summary-open">
        {{
          (summary().openExercises === 1
            ? 'workout.finishSheet.openOne'
            : 'workout.finishSheet.open'
          ) | translate: { exercises: summary().openExercises, sets: summary().openSets }
        }}
      </p>
    }
    @if (data.correction; as correction) {
      <div class="correction" data-testid="end-correction">
        <p class="correction-text">
          {{
            'workout.finishSheet.forgotten'
              | translate: { time: format.date(correction.endedAt, 'time') }
          }}
        </p>
        <gp-switch
          data-testid="end-correction-switch"
          [label]="'workout.finishSheet.correctEnd' | translate"
          [value]="correct()"
          (valueChange)="correct.set($event)"
        />
      </div>
    }
    <div class="actions">
      <button gpButton size="training" type="button" data-testid="finish-save" (click)="save()">
        {{ 'workout.finishSheet.save' | translate }}
      </button>
      <button gpButton="secondary" type="button" data-testid="finish-continue" (click)="close()">
        {{ 'workout.finishSheet.continue' | translate }}
      </button>
      <button gpButton="danger" type="button" data-testid="finish-discard" (click)="discard()">
        {{ 'workout.finishSheet.discard' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .stats {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: var(--gp-space-2);
      margin: 0;
    }

    .stat {
      display: grid;
      gap: var(--gp-space-1);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
    }

    dt {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
    }

    dd {
      margin: 0;
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-m);
    }

    .times,
    .open,
    .correction-text {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }

    .correction {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-notice-tint);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class FinishSheet {
  protected readonly data = inject<FinishSheetData>(SHEET_DATA);
  protected readonly format = inject(FormatService);
  private readonly ref = inject<SheetRef<FinishChoice>>(SheetRef);

  /** Vergessenes Ende übernehmen; vorgeschlagen, also an. */
  protected readonly correct = signal(true);
  protected readonly summary = computed(() =>
    this.data.correction && this.correct() ? this.data.correction.summary : this.data.summary,
  );

  protected save(): void {
    const correctedEnd =
      this.data.correction && this.correct() ? this.data.correction.endedAt : undefined;
    this.ref.close(correctedEnd ? { action: 'save', correctedEnd } : { action: 'save' });
  }

  protected discard(): void {
    this.ref.close({ action: 'discard' });
  }

  protected close(): void {
    this.ref.close();
  }
}
