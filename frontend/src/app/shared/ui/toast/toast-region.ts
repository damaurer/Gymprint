import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../icon/icon';
import { Button } from '../button/button';
import { Toast, ToastService } from './toast.service';

/**
 * Anzeige der Toasts: über der Bottom-Navigation, ab Desktop unten rechts; mit `placement: 'top'` am oberen Rand
 * (#119). Beide Live-Bereiche sind immer im DOM, damit Screenreader neue Meldungen sicher ansagen (role="status").
 */
@Component({
  selector: 'gp-toast-region',
  imports: [Button, Icon, NgTemplateOutlet, TranslatePipe],
  template: `
    <div class="region top" role="status" aria-live="polite">
      @for (toast of top(); track toast.id) {
        <ng-container *ngTemplateOutlet="entry; context: { $implicit: toast }" />
      }
    </div>
    <div class="region" role="status" aria-live="polite">
      @for (toast of bottom(); track toast.id) {
        <ng-container *ngTemplateOutlet="entry; context: { $implicit: toast }" />
      }
    </div>
    <ng-template #entry let-toast>
      <div
        class="toast"
        (mouseenter)="pause(toast)"
        (mouseleave)="onLeave(toast, $event)"
        (focusin)="pause(toast)"
        (focusout)="onLeave(toast, $event)"
      >
        <span class="message">{{ toast.message }}</span>
        @if (toast.actionLabel && toast.action) {
          <button gpButton="text" type="button" (click)="act(toast)">
            {{ toast.actionLabel }}
          </button>
        }
        <button
          gpButton="icon"
          type="button"
          class="close"
          [attr.aria-label]="'ui.toast.close' | translate"
          (click)="service.dismiss(toast.id)"
        >
          <gp-icon name="close" />
        </button>
      </div>
    </ng-template>
  `,
  styleUrl: './toast-region.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ToastRegion {
  protected readonly service = inject(ToastService);
  protected readonly toasts = this.service.toasts;
  protected readonly top = computed(() => this.toasts().filter((t) => t.placement === 'top'));
  protected readonly bottom = computed(() => this.toasts().filter((t) => t.placement !== 'top'));
  /** Laufende Ausblend-Timer; null heißt pausiert. */
  private readonly timers = new Map<number, ReturnType<typeof setTimeout> | null>();

  constructor() {
    effect(() => {
      const ids = new Set(this.toasts().map((toast) => toast.id));
      for (const toast of this.toasts()) {
        if (!this.timers.has(toast.id)) this.resume(toast);
      }
      for (const [id, timer] of this.timers) {
        if (!ids.has(id)) {
          clearTimeout(timer ?? undefined);
          this.timers.delete(id);
        }
      }
    });
    inject(DestroyRef).onDestroy(() =>
      this.timers.forEach((timer) => clearTimeout(timer ?? undefined)),
    );
  }

  protected act(toast: Toast): void {
    toast.action?.();
    this.service.dismiss(toast.id);
  }

  protected pause(toast: Toast): void {
    clearTimeout(this.timers.get(toast.id) ?? undefined);
    this.timers.set(toast.id, null);
  }

  /** Läuft erst weiter, wenn weder Zeiger noch Fokus auf dem Toast liegen. */
  protected onLeave(toast: Toast, event: MouseEvent | FocusEvent): void {
    const element = event.currentTarget as HTMLElement;
    const focusInside =
      event instanceof FocusEvent
        ? element.contains(event.relatedTarget as Node | null)
        : element.contains(document.activeElement);
    const hovered = event instanceof FocusEvent && element.matches(':hover');
    if (!focusInside && !hovered) this.resume(toast);
  }

  protected resume(toast: Toast): void {
    clearTimeout(this.timers.get(toast.id) ?? undefined);
    this.timers.set(
      toast.id,
      setTimeout(() => this.service.dismiss(toast.id), toast.duration),
    );
  }
}
