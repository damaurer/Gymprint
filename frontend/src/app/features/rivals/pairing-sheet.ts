import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { countdown } from '../../core/rivals/rival-pairing';
import { Icon } from '../../shared/icon/icon';
import { Avatar } from '../../shared/ui/avatar/avatar';
import { Button } from '../../shared/ui/button/button';
import { ConnectFlow } from './connect-flow';
import { SHEET_DATA } from '../../shared/ui/sheet/sheet-ref';

/** Handlung je Fehler (docs/04 §5.22, docs/07 11.10). */
const ERROR_ACTIONS = {
  expired: { qr: 'rescan', link: 'rescan', code: 'reenter', display: 'retry' },
} as const;

/**
 * Sheet des Verbindens bei beiden Personen (#117, Artboards `VerbindenBestaetigen`, `VerbindenWarten`,
 * `VerbindenErfolg`, `VerbindenFehler`): Name und Initialen der Gegenseite, was ab jetzt geteilt wird, „Verbinden“
 * und „Abbrechen“; danach „Warte auf … “ mit Restzeit, Häkchen oder der Fehler mit seiner Handlung. Der Inhalt folgt
 * dem {@link ConnectFlow} des Bildschirms.
 */
@Component({
  selector: 'gp-rival-pairing-sheet',
  imports: [Avatar, Button, Icon, TranslatePipe],
  template: `
    @if (view(); as v) {
      @switch (v.phase) {
        @case ('success') {
          <div class="success" data-testid="rival-pairing-success">
            <span class="badge" aria-hidden="true"><gp-icon name="check" /></span>
            <div role="status">
              <h2 class="title">
                {{ 'rivals.connect.sheet.success' | translate: { name: firstName() } }}
              </h2>
            </div>
            <p class="text">{{ 'rivals.connect.sheet.successText' | translate }}</p>
            <button gpButton type="button" data-testid="rival-pairing-done" (click)="flow.finish()">
              {{ 'rivals.connect.sheet.done' | translate }}
            </button>
          </div>
        }
        @case ('error') {
          <div class="error" data-testid="rival-pairing-error">
            <div class="error-head">
              <gp-icon name="warning" class="error-icon" />
              <div role="alert">
                <h2 class="title">
                  {{ 'rivals.connect.error.' + v.error + '.title' | translate }}
                </h2>
              </div>
            </div>
            <p class="text">{{ 'rivals.connect.error.' + v.error + '.text' | translate }}</p>
            <button gpButton type="button" data-testid="rival-pairing-retry" (click)="flow.retry()">
              {{ 'rivals.connect.sheet.' + action() | translate }}
            </button>
          </div>
        }
        @default {
          <div class="person">
            @if (v.name) {
              <gp-avatar class="avatar" [name]="v.name" />
            }
            <div class="who">
              <span class="label">{{ 'rivals.connect.sheet.wants' | translate }}</span>
              <span class="name" data-testid="rival-pairing-name">{{
                v.name ?? ('shell.loading' | translate)
              }}</span>
            </div>
          </div>
          <p class="text">{{ 'rivals.connect.sheet.shares' | translate }}</p>
          @if (v.phase === 'waiting') {
            <p class="waiting" role="status" data-testid="rival-pairing-waiting">
              <span class="dots" aria-hidden="true"><span></span><span></span><span></span></span>
              {{ 'rivals.connect.sheet.waiting' | translate: { name: firstName() } }}
              <span class="gp-num remaining">{{
                'rivals.connect.sheet.remaining' | translate: { time: remaining() }
              }}</span>
            </p>
          } @else {
            <button
              gpButton
              type="button"
              data-testid="rival-pairing-confirm"
              [disabled]="v.busy || !v.pairingId"
              (click)="flow.confirm()"
            >
              {{ 'rivals.connect.sheet.connect' | translate }}
            </button>
          }
          <button
            gpButton="text"
            type="button"
            data-testid="rival-pairing-cancel"
            (click)="flow.cancel()"
          >
            {{ 'rivals.connect.sheet.cancel' | translate }}
          </button>
        }
      }
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }
    .person {
      display: flex;
      gap: var(--gp-space-4);
      align-items: center;
    }
    .avatar {
      flex: none;
      width: 60px;
      height: 60px;
    }
    .who {
      display: grid;
      gap: 2px;
    }
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
    .name {
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .text {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .waiting {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      align-items: center;
      justify-content: center;
      margin: 0;
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-text);
      font-weight: 600;
    }
    .remaining {
      color: var(--gp-color-text-muted);
      font-weight: 400;
    }
    .dots {
      display: inline-flex;
      gap: 4px;
    }
    .dots span {
      width: 6px;
      height: 6px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action);
      animation: dot var(--gp-motion-breathe);
    }
    .dots span:nth-child(2) {
      animation-delay: 0.3s;
    }
    .dots span:nth-child(3) {
      animation-delay: 0.6s;
    }
    @keyframes dot {
      50% {
        opacity: 0.3;
      }
    }
    .success {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: center;
      text-align: center;
    }
    .badge {
      display: grid;
      place-items: center;
      width: 72px;
      height: 72px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      box-shadow: var(--gp-glow-action);
    }
    .badge gp-icon {
      width: 40px;
      height: 40px;
    }
    .success button,
    .error button {
      justify-self: stretch;
    }
    .error {
      display: grid;
      gap: var(--gp-space-3);
    }
    .error-head {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
    }
    .error-icon {
      flex: none;
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalPairingSheet {
  protected readonly flow = inject<ConnectFlow>(SHEET_DATA);

  protected readonly view = this.flow.pairing;
  protected readonly firstName = computed(() => this.view()?.name?.split(/\s+/)[0] ?? '');
  protected readonly remaining = computed(() => countdown(this.flow.pairingRemaining()));
  protected readonly action = computed(() => {
    const view = this.view();
    if (!view?.error) return 'close';
    if (view.error === 'expired') return ERROR_ACTIONS.expired[view.via];
    if (view.error === 'deadline' || view.error === 'notConnected') return 'retry';
    return 'close';
  });
}
