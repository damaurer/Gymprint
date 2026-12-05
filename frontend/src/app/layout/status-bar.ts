import { ChangeDetectionStrategy, Component, computed, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../shared/icon/icon';

/**
 * Statuszeile unter der Kopfzeile (docs/04 §4.1): nur bei Bedarf, schmal, gedämpft, antippbar für
 * Details. Der Live-Bereich steht immer im DOM, damit neue Hinweise angesagt werden.
 * Gefüllt von der Synchronisation (#50), vom Service Worker (#38) und von der Anmeldung (#42).
 */
@Component({
  selector: 'gp-status-bar',
  imports: [Icon, TranslatePipe],
  template: `
    <div class="region" role="status">
      @if (visible()) {
        <div class="bar">
          <!-- Nur mit Inhalt: Ein leerer Knopf hätte keinen Namen (axe button-name) -->
          @if (offline() || pending() > 0 || conflicts() > 0) {
            <button type="button" class="details" (click)="details.emit()">
              @if (offline()) {
                <span class="item offline">
                  <gp-icon name="cloud-off" />
                  {{ 'shell.status.offline' | translate }}
                </span>
              }
              @if (pending() > 0) {
                <span class="item gp-num">
                  {{
                    (pending() === 1 ? 'shell.status.pendingOne' : 'shell.status.pendingOther')
                      | translate: { count: pending() }
                  }}
                </span>
              }
              @if (conflicts() > 0) {
                <span class="item conflict gp-num">
                  <gp-icon name="warning" />
                  {{
                    (conflicts() === 1 ? 'shell.status.conflictOne' : 'shell.status.conflictOther')
                      | translate: { count: conflicts() }
                  }}
                </span>
              }
            </button>
          }
          @if (signedOut()) {
            <span class="item signed-out">
              <gp-icon name="warning" />
              {{ 'shell.status.signedOut' | translate }}
            </span>
            <button type="button" class="reload" (click)="signIn.emit()">
              {{ 'shell.status.signIn' | translate }}
            </button>
          }
          @if (updateAvailable()) {
            <span class="item update">{{ 'shell.status.update' | translate }}</span>
            <button type="button" class="reload" (click)="update.emit()">
              {{ 'shell.status.reload' | translate }}
            </button>
          }
        </div>
      }
    </div>
  `,
  styles: `
    .bar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2) var(--gp-space-4);
      padding: 0 var(--gp-page-margin);
      border-bottom: 1px solid var(--gp-color-outline);
      background: var(--gp-color-surface);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .details {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-1) var(--gp-space-4);
      min-height: var(--gp-touch-min);
      padding: 0;
      border: 0;
      background: none;
      color: inherit;
      font: inherit;
      text-align: left;
    }

    .item {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-2);
      --gp-icon-size: 18px;
    }

    .conflict,
    .signed-out {
      color: var(--gp-color-notice-text);
    }

    .reload {
      min-height: var(--gp-touch-min);
      margin-left: auto;
      padding: 0 var(--gp-space-3);
      border: 0;
      background: none;
      color: var(--gp-color-action-text);
      font: inherit;
      font-weight: 700;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatusBar {
  readonly offline = input(false);
  readonly pending = input(0);
  readonly conflicts = input(0);
  readonly updateAvailable = input(false);
  /** Sitzung abgelaufen (#42): lokale Daten bleiben, nur erneut anmelden. */
  readonly signedOut = input(false);
  /** Antippen der Hinweise: Details zu Synchronisation und Konflikten (#50). */
  readonly details = output<void>();
  /** Neue Version laden (#38). */
  readonly update = output<void>();
  /** Erneut anmelden (#42). */
  readonly signIn = output<void>();

  protected readonly visible = computed(
    () =>
      this.offline() ||
      this.pending() > 0 ||
      this.conflicts() > 0 ||
      this.updateAvailable() ||
      this.signedOut(),
  );
}
