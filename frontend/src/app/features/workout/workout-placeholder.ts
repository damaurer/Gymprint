import { ChangeDetectionStrategy, Component, DestroyRef, inject } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { BackStackService } from '../../core/navigation/back-stack.service';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { ConfirmService } from '../../shared/ui/confirm/confirm';

/**
 * Aktives Training im Vollbild, ohne Rahmen (Platzhalter bis #59). Zeigt schon das Zurück-Verhalten
 * (docs/04 §7): Die Zurück-Geste fragt nach, statt das Training unbemerkt zu verlassen.
 */
@Component({
  selector: 'gp-workout-placeholder',
  imports: [EmptyState, TranslatePipe],
  template: `
    <main class="workout">
      <h1 class="gp-sr-only">{{ 'workout.title' | translate }}</h1>
      <gp-empty-state
        icon="play"
        [title]="'workout.title' | translate"
        [text]="'shell.placeholder.text' | translate"
      />
    </main>
  `,
  styles: `
    .workout {
      min-height: 100dvh;
      padding: env(safe-area-inset-top) var(--gp-page-margin) env(safe-area-inset-bottom);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class WorkoutPlaceholder {
  private readonly confirm = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly intercept = inject(BackStackService).intercept(() => void this.askLeave());

  constructor() {
    inject(DestroyRef).onDestroy(() => this.intercept.dispose());
  }

  private async askLeave(): Promise<void> {
    const t = (key: string) => this.translate.instant(`workout.leave.${key}`) as string;
    const leave = await this.confirm.confirm({
      title: t('title'),
      message: t('message'),
      confirmLabel: t('confirm'),
      cancelLabel: t('cancel'),
    });
    if (leave) await this.intercept.leave();
  }
}
