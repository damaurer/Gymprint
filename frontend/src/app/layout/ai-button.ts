import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
} from '@angular/core';
import { Router } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import { TranslateService } from '@ngx-translate/core';
import { Observable } from 'rxjs';

import { Icon } from '../shared/icon/icon';
import { AiState } from './shell-state.service';

/** Ab dieser Dauer gilt ein Drücken als lang (Spracheingabe, #114). */
const LONG_PRESS_MS = 500;
const STATES: readonly AiState[] = ['ready', 'working', 'action', 'error'];

/**
 * KI-Schaltfläche (docs/04 §4.1, §8): Link zum KI-Trainer mit Zustand als Licht und als Text.
 * `fab` ist die runde Schaltfläche der Bottom-Navigation und der Schiene, `entry` der Eintrag in der
 * Seitenleiste mit sichtbarem Zustandstext. Langes Drücken meldet `longPress` statt zu navigieren.
 */
@Component({
  selector: 'gp-ai-button',
  imports: [Icon],
  template: `
    <a
      class="link"
      href="/coach"
      [attr.aria-label]="label()"
      [attr.aria-current]="active() ? 'page' : null"
      (click)="onClick($event)"
      (pointerdown)="pressStart()"
      (pointerup)="pressEnd()"
      (pointerleave)="pressEnd()"
      (pointercancel)="pressEnd()"
      (contextmenu)="onContextMenu($event)"
    >
      <span class="orb" aria-hidden="true">
        <span class="core">
          @if (variant() === 'fab') {
            <gp-icon name="ai" />
          }
        </span>
      </span>
      @if (variant() === 'entry') {
        <span class="text" aria-hidden="true">
          <span class="name">{{ texts()['shell.ai.name'] }}</span>
          <!-- Leerzeichen als Textknoten: sichtbarer Text „KI-Trainer bereit“ entspricht dem Namen -->
          {{ ' ' }}<span class="status">{{ status() }}</span>
        </span>
      }
    </a>
  `,
  styleUrl: './ai-button.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class]': "'gp-ai-' + variant() + ' state-' + state()",
  },
})
export class AiButton {
  readonly state = input<AiState>('ready');
  readonly variant = input<'fab' | 'entry'>('fab');
  /** Kurzer Zusatz zum Zustand, z. B. „Planvorschlag“ bei „Aktion nötig“. */
  readonly detail = input<string | null>(null);
  readonly active = input(false);
  readonly longPress = output<void>();

  private readonly router = inject(Router);
  protected readonly texts = toSignal(
    inject(TranslateService).stream([
      'shell.ai.name',
      ...STATES.map((state) => `shell.ai.state.${state}`),
    ]) as Observable<Record<string, string>>,
    { initialValue: {} as Record<string, string> },
  );

  protected readonly status = computed(() => {
    const state = this.texts()[`shell.ai.state.${this.state()}`] ?? '';
    const detail = this.detail();
    return detail ? `${state}: ${detail}` : state;
  });

  /**
   * Zugänglicher Name: „KI-Trainer, bereit“ – der Zustand nie nur über Farbe. Im Eintrag der
   * Seitenleiste genau der sichtbare Text („KI-Trainer bereit“), damit Sprachsteuerung ihn findet
   * (WCAG 2.5.3, axe label-content-name-mismatch).
   */
  protected readonly label = computed(() => {
    const name = this.texts()['shell.ai.name'] ?? '';
    return this.variant() === 'entry' ? `${name} ${this.status()}` : `${name}, ${this.status()}`;
  });
  private timer?: ReturnType<typeof setTimeout>;
  private longPressed = false;

  constructor() {
    inject(DestroyRef).onDestroy(() => clearTimeout(this.timer));
  }

  protected pressStart(): void {
    this.longPressed = false;
    clearTimeout(this.timer);
    this.timer = setTimeout(() => {
      this.longPressed = true;
      this.longPress.emit();
    }, LONG_PRESS_MS);
  }

  protected pressEnd(): void {
    clearTimeout(this.timer);
  }

  protected onContextMenu(event: Event): void {
    // Langes Drücken auf Touch-Geräten öffnet sonst das Linkmenü des Browsers.
    if (this.longPressed) event.preventDefault();
  }

  protected onClick(event: MouseEvent): void {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.button !== 0) return;
    event.preventDefault();
    if (this.longPressed) {
      this.longPressed = false;
      return;
    }
    void this.router.navigateByUrl('/coach');
  }
}
