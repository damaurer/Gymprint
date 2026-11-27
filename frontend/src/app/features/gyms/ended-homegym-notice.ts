import { ChangeDetectionStrategy, Component, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { EndedHomegym } from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { Button } from '../../shared/ui/button/button';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Hinweis zu einem Homegym, dessen Mitnutzung endete (#89, FA-GYM-18c): Pläne und Trainings bleiben, die
 * Ausführbarkeit wird dort nicht mehr geprüft. Angebot „Eigenes Homegym als Kopie anlegen“ aus dem letzten Stand auf
 * dem Gerät, oder ausblenden.
 */
@Component({
  selector: 'gp-ended-homegym-notice',
  imports: [Button, TranslatePipe],
  template: `
    <section
      class="notice"
      role="note"
      data-testid="ended-homegym"
      [attr.aria-label]="ended().name"
    >
      <h3 class="title">{{ 'gyms.ended.title' | translate: { name: ended().name } }}</h3>
      <p>{{ 'gyms.ended.text' | translate }}</p>
      <div class="buttons">
        <button
          gpButton
          type="button"
          data-testid="ended-homegym-copy"
          [disabled]="busy()"
          (click)="copy()"
        >
          {{ 'gyms.ended.copy' | translate }}
        </button>
        <button gpButton="text" type="button" [disabled]="busy()" (click)="dismiss()">
          {{ 'gyms.ended.dismiss' | translate }}
        </button>
      </div>
    </section>
  `,
  styles: `
    .notice {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background:
        linear-gradient(var(--gp-color-notice-tint), var(--gp-color-notice-tint)),
        var(--gp-color-surface);
    }

    .title {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .buttons {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EndedHomegymNotice {
  readonly ended = input.required<EndedHomegym>();

  private readonly homegyms = inject(HomegymShareService);
  private readonly router = inject(Router);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly busy = signal(false);

  protected async copy(): Promise<void> {
    this.busy.set(true);
    try {
      const id = await this.homegyms.copy(this.ended());
      this.toasts.show(this.translate.instant('gyms.ended.copied') as string);
      await this.router.navigate(['/gyms', id]);
    } finally {
      this.busy.set(false);
    }
  }

  protected dismiss(): Promise<void> {
    return this.homegyms.dismiss(this.ended().gymId);
  }
}
