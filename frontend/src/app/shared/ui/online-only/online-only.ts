import {
  DOCUMENT,
  DestroyRef,
  Directive,
  ElementRef,
  Renderer2,
  effect,
  inject,
  input,
} from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ConnectivityService } from '../../../core/offline/connectivity.service';

let nextId = 0;

/**
 * Schaltfläche nur online (#50, docs/04 §6): offline deaktiviert, mit sichtbarem Grund direkt darunter, über
 * `aria-describedby` verknüpft. Ohne Wert gilt „Nur online verfügbar“; ein eigener Schlüssel nennt den Grund genauer.
 *
 * ```html
 * <button gpButton gpOnlineOnly="coach.offline.reason" (click)="ask()">…</button>
 * ```
 */
@Directive({
  selector: 'button[gpOnlineOnly], a[gpOnlineOnly]',
  host: {
    '[attr.disabled]': 'offline() && isButton ? "" : null',
    '[class.gp-offline]': 'offline()',
    '(click)': 'onClick($event)',
  },
})
export class OnlineOnly {
  /** Übersetzungsschlüssel für den Grund. */
  readonly gpOnlineOnly = input<string>('');

  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
  private readonly renderer = inject(Renderer2);
  private readonly document = inject(DOCUMENT);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly isButton = this.host.tagName === 'BUTTON';
  private hint: HTMLElement | null = null;
  private disabledLink = false;
  private readonly hintId = `gp-online-only-${++nextId}`;

  constructor() {
    effect(() => {
      const offline = this.offline();
      if (offline) this.showHint(this.gpOnlineOnly() || 'ui.onlineOnly.reason');
      else this.removeHint();
      // Nur Links: eine Host-Bindung an aria-disabled würde bei Schaltflächen die eigene Bindung der Vorlage
      // überschreiben (z. B. „nicht wiederherstellbar“ im Verlauf, #110).
      if (this.isButton) return;
      if (offline) {
        this.renderer.setAttribute(this.host, 'aria-disabled', 'true');
        this.disabledLink = true;
      } else if (this.disabledLink) {
        this.renderer.removeAttribute(this.host, 'aria-disabled');
        this.disabledLink = false;
      }
    });
    inject(DestroyRef).onDestroy(() => this.removeHint());
  }

  /** Links lassen sich nicht deaktivieren; offline fängt der Klick ab. */
  protected onClick(event: Event): void {
    if (this.offline() && !this.isButton) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }

  private showHint(key: string): void {
    if (!this.hint) {
      this.hint = this.document.createElement('span');
      this.hint.id = this.hintId;
      this.hint.className = 'gp-online-only-hint';
      this.host.after(this.hint);
      this.renderer.setAttribute(this.host, 'aria-describedby', this.hintId);
    }
    this.hint.textContent = this.translate.instant(key) as string;
  }

  private removeHint(): void {
    if (!this.hint) return;
    this.hint.remove();
    this.hint = null;
    this.renderer.removeAttribute(this.host, 'aria-describedby');
  }
}
