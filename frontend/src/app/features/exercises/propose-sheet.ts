import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { NotSyncedError, OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { OriginBadge } from './origin-badge';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface ProposeSheetData {
  readonly id: string;
  readonly name: string;
}

/** `proposed`: vorgeschlagen · `use`: die Person nimmt stattdessen eine vorhandene Übung. */
export type ProposeSheetResult = { kind: 'proposed' } | { kind: 'use'; id: string };

type State = 'loading' | 'ready' | 'notSynced' | 'failed';

/**
 * „Für alle vorschlagen“ (FA-EXER-10, #56) als Sheet: erklärt, dass die Übung danach für alle sichtbar und nicht mehr
 * änderbar ist, und fragt beim Server nach ähnlichen Übungen für alle (FA-EXER-14). Gibt es welche, stehen sie als
 * „Meinst du …?“ mit „Diese verwenden“ da, und Vorschlagen heißt „Trotzdem vorschlagen“. Nur online.
 */
@Component({
  selector: 'gp-propose-sheet',
  imports: [Button, OnlineOnly, OriginBadge, TranslatePipe],
  template: `
    <h2 class="title">{{ 'exercises.propose.title' | translate }}</h2>
    <p>{{ 'exercises.propose.text' | translate: { name: data.name } }}</p>

    @switch (state()) {
      @case ('loading') {
        <p class="hint" role="status">{{ 'exercises.propose.checking' | translate }}</p>
      }
      @case ('notSynced') {
        <p class="error" role="alert">{{ 'exercises.propose.notSynced' | translate }}</p>
      }
      @case ('failed') {
        <p class="error" role="alert">{{ 'exercises.propose.failed' | translate }}</p>
      }
    }

    @if (similar().length > 0) {
      <section class="similar" aria-labelledby="propose-similar" data-testid="propose-similar">
        <h3 id="propose-similar" class="label">{{ 'exercises.form.similarTitle' | translate }}</h3>
        <ul class="list" role="list">
          @for (exercise of similar(); track exercise.id) {
            <li class="item">
              <span class="name">{{ lang() === 'de' ? exercise.nameDe : exercise.nameEn }}</span>
              <gp-origin-badge [exercise]="exercise" />
              <button gpButton="secondary" type="button" (click)="use(exercise)">
                {{ 'exercises.form.useThis' | translate }}
              </button>
            </li>
          }
        </ul>
      </section>
    }

    <div class="buttons">
      <button
        gpButton
        gpOnlineOnly
        type="button"
        data-testid="propose-confirm"
        [disabled]="state() !== 'ready' || busy()"
        (click)="propose()"
      >
        {{
          (similar().length > 0 ? 'exercises.propose.anyway' : 'exercises.propose.confirm')
            | translate
        }}
      </button>
      <button gpButton="secondary" type="button" (click)="ref.close()">
        {{ 'exercises.form.cancel' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-muted);
    }

    .error {
      color: var(--gp-color-error-text);
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .similar,
    .list {
      display: grid;
      gap: var(--gp-space-2);
    }

    .list {
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2) var(--gp-space-3);
    }

    .name {
      flex: 1;
      min-width: 8rem;
      font-weight: 600;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProposeSheet {
  protected readonly ref = inject<SheetRef<ProposeSheetResult>>(SheetRef);
  protected readonly data = inject<ProposeSheetData>(SHEET_DATA);
  private readonly own = inject(OwnExerciseService);
  protected readonly lang = inject(PreferencesService).language;

  protected readonly state = signal<State>('loading');
  protected readonly similar = signal<LibraryExercise[]>([]);
  protected readonly busy = signal(false);

  constructor() {
    void this.check();
  }

  protected use(exercise: LibraryExercise): void {
    this.ref.close({ kind: 'use', id: exercise.id });
  }

  protected async propose(): Promise<void> {
    this.busy.set(true);
    try {
      await this.own.propose(this.data.id, this.similar().length > 0);
      this.ref.close({ kind: 'proposed' });
    } catch (error) {
      // Inzwischen ist eine ähnliche Übung dazugekommen: zeigen statt still vorzuschlagen
      if (error instanceof HttpErrorResponse && error.status === 409) await this.check();
      else this.state.set(error instanceof NotSyncedError ? 'notSynced' : 'failed');
    } finally {
      this.busy.set(false);
    }
  }

  private async check(): Promise<void> {
    this.state.set('loading');
    try {
      this.similar.set(await this.own.similarOnServer(this.data.id));
      this.state.set('ready');
    } catch (error) {
      this.state.set(error instanceof NotSyncedError ? 'notSynced' : 'failed');
    }
  }
}
