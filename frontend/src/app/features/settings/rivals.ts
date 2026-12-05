import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { DEFAULT_QUIET_HOURS, consented, quietHours } from '../../core/rivals/rival';
import { RivalOverview, RivalService } from '../../core/rivals/rival.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Field, Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { RivalRevokeChoice, RivalRevokeData, RivalRevokeSheet } from './rival-revoke-sheet';

/** Ortszeit `HH:mm` wie auf dem Server (`RivalProfileSyncHandler`). */
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

/**
 * Einstellungen → Kontrahenten (#115, FA-SET-13, docs/04 §5.12, Artboard `EinstellungenKontrahenten`): Schalter für den
 * Modus (aus = pausieren; ohne Einwilligung führt „an“ durch die drei Schritte), Werte mitteilen, Details verbergen,
 * Ruhezeit von–bis, Wege zu Kontrahenten und blockierten Personen und „Einwilligung widerrufen“ (Sheet
 * `EinwilligungWiderrufen`). Einstellungen gehen offline über die Warteschlange, der Widerruf nur online. Name und
 * Geschlecht werden hier nicht geändert, sondern im Konto bzw. Fitnessprofil.
 */
@Component({
  selector: 'gp-rival-settings',
  imports: [
    Button,
    Card,
    NgTemplateOutlet,
    Field,
    Icon,
    Input,
    OnlineOnly,
    RouterLink,
    Switch,
    TranslatePipe,
  ],
  template: `
    @let status = rivals.status();
    @let profile = rivals.profile();
    <div class="page">
      <p class="eyebrow">{{ 'settings.rivals.eyebrow' | translate }}</p>

      @if (status === 'excluded') {
        <p class="notice" role="status" data-testid="rival-settings-excluded">
          @if (profile?.excludedUntil; as until) {
            {{ 'settings.rivals.excludedUntil' | translate: { date: excludedUntilText(until) } }}
          } @else {
            {{ 'settings.rivals.excluded' | translate }}
          }
        </p>
        @if (profile?.consentVersion) {
          <ng-container *ngTemplateOutlet="revokeCard" />
        }
      } @else {
        @if (status === 'outdated') {
          <div class="notice" role="status" data-testid="rival-settings-outdated">
            <p>{{ 'settings.rivals.outdated' | translate }}</p>
            <a gpButton="secondary" routerLink="/rivals/consent">
              {{ 'settings.rivals.outdatedAction' | translate }}
            </a>
          </div>
        }
        <gp-card class="rows">
          <gp-switch
            data-testid="rival-settings-mode"
            [label]="'settings.rivals.mode' | translate"
            [hint]="'settings.rivals.modeHint' | translate"
            [value]="mode()"
            (valueChange)="toggleMode($event)"
          />
          @if (status === 'none') {
            <p class="hint" data-testid="rival-settings-off">
              {{ 'settings.rivals.off' | translate }}
            </p>
          }
        </gp-card>

        @if (consented() && profile) {
          <gp-card class="rows">
            <gp-switch
              data-testid="rival-settings-share-values"
              [label]="'settings.rivals.shareValues' | translate"
              [hint]="'settings.rivals.shareValuesHint' | translate: { value: example() }"
              [value]="profile.shareValues"
              (valueChange)="rivals.update({ shareValues: $event })"
            />
            <gp-switch
              data-testid="rival-settings-hide-details"
              [label]="'settings.rivals.hideDetails' | translate"
              [hint]="'settings.rivals.hideDetailsHint' | translate"
              [value]="profile.hideDetails"
              (valueChange)="rivals.update({ hideDetails: $event })"
            />
            <gp-switch
              data-testid="rival-settings-quiet"
              [label]="'settings.rivals.quiet' | translate"
              [hint]="'settings.rivals.quietHint' | translate"
              [value]="quiet() !== null"
              (valueChange)="toggleQuiet($event)"
            />
            @if (quiet(); as hours) {
              <div class="times">
                <gp-field [label]="'settings.rivals.quietFrom' | translate">
                  <input
                    gpInput
                    type="time"
                    step="60"
                    data-testid="rival-settings-quiet-from"
                    [value]="hours.from"
                    (change)="changeQuiet('quietFrom', $any($event.target).value)"
                  />
                </gp-field>
                <gp-field [label]="'settings.rivals.quietTo' | translate">
                  <input
                    gpInput
                    type="time"
                    step="60"
                    data-testid="rival-settings-quiet-to"
                    [value]="hours.to"
                    (change)="changeQuiet('quietTo', $any($event.target).value)"
                  />
                </gp-field>
              </div>
            }
          </gp-card>

          <gp-card class="rows">
            @if (status === 'active') {
              <a class="row" routerLink="/rivals/connect" data-testid="rival-settings-connect">
                <span class="label">{{ 'settings.rivals.connect' | translate }}</span>
                <gp-icon name="qr-code" />
              </a>
            }
            <a class="row" routerLink="/rivals/blocked" data-testid="rival-settings-blocked">
              <span class="label">{{ 'settings.rivals.blocked' | translate }}</span>
              @if (overview(); as o) {
                <span class="count">{{ o.blocked }}</span>
              }
              <gp-icon name="chevron-right" />
            </a>
            <a class="row" routerLink="/rivals/all" data-testid="rival-settings-all">
              <span class="label">{{ 'settings.rivals.all' | translate }}</span>
              @if (overview(); as o) {
                <span class="count">{{ o.rivals }}</span>
              }
              <gp-icon name="chevron-right" />
            </a>
          </gp-card>
        }

        <p class="hint">
          {{ 'settings.rivals.identity' | translate }}
          <a routerLink="/profile">{{ 'settings.coach.profile' | translate }}</a>
        </p>

        @if (status !== 'none') {
          <ng-container *ngTemplateOutlet="revokeCard" />
        }
      }
    </div>
    <!-- Widerruf geht immer, auch nach einem Ausschluss (Art. 7 Abs. 3 DSGVO, E-71) -->
    <ng-template #revokeCard>
      <gp-card class="rows">
        <button
          type="button"
          class="row revoke"
          data-testid="rival-settings-revoke"
          gpOnlineOnly="settings.rivals.revokeOffline"
          [disabled]="busy() || offline()"
          (click)="revoke()"
        >
          <span class="text">
            <span class="label">{{ 'settings.rivals.revoke' | translate }}</span>
            <span class="hint">{{ 'settings.rivals.revokeHint' | translate }}</span>
          </span>
        </button>
      </gp-card>
    </ng-template>
  `,
  styles: `
    .page {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 640px;
    }

    .eyebrow {
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-action-text);
    }

    .rows {
      display: grid;
      gap: var(--gp-space-2);
    }

    .notice {
      display: grid;
      gap: var(--gp-space-2);
      justify-items: start;
      margin: 0;
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-notice-tint);
      color: var(--gp-color-notice-text);
    }

    .notice p {
      margin: 0;
    }

    .hint {
      margin: 0;
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .hint a {
      color: var(--gp-color-action-text);
    }

    .times {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--gp-space-3);
    }

    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      color: var(--gp-color-text);
      text-decoration: none;
      background: none;
      border: 0;
      padding: 0;
      font: inherit;
      text-align: start;
      width: 100%;
      cursor: pointer;
    }

    .row .label {
      flex: 1;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .count {
      color: var(--gp-color-text-secondary);
      font-variant-numeric: tabular-nums;
    }

    .row gp-icon {
      color: var(--gp-color-text-muted);
    }

    .revoke .label {
      color: var(--gp-color-error-text);
    }

    .revoke:disabled {
      cursor: default;
      opacity: 0.6;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalSettings {
  protected readonly rivals = inject(RivalService);
  private readonly format = inject(FormatService);
  private readonly router = inject(Router);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly busy = signal(false);

  protected excludedUntilText(until: string): string {
    return this.format.date(until, 'long');
  }
  protected readonly overview = signal<RivalOverview | null>(null);
  /** Schalter folgt dem Stand; ein Wechsel ohne Einwilligung springt zurück, bis die drei Schritte durch sind. */
  protected readonly mode = signal(false);

  protected readonly consented = computed(() => consented(this.rivals.status()));
  protected readonly quiet = computed(() => quietHours(this.rivals.profile()));
  protected readonly example = computed(() => `${this.format.weight(85)} × 5`);

  constructor() {
    effect(() => {
      const active = this.rivals.status() === 'active';
      untracked(() => this.mode.set(active));
    });
    // Zahlen der Kontrahenten nur mit Verbindung und Einwilligung; ohne bleibt die Zeile ohne Zahl
    effect(() => {
      if (!this.consented() || this.offline()) return;
      untracked(() => {
        this.rivals.overview().then(
          (overview) => this.overview.set(overview),
          () => undefined,
        );
      });
    });
  }

  protected async toggleMode(on: boolean): Promise<void> {
    this.mode.set(on);
    if (on && !this.consented()) {
      // Einschalten nur über die Einwilligung (FA-RIVAL-02); bei neuer Fassung ebenso
      this.mode.set(false);
      await this.router.navigateByUrl('/rivals/consent');
      return;
    }
    await this.rivals.update({ active: on });
    if (!on) this.toasts.show(this.translate.instant('settings.rivals.paused'));
  }

  protected toggleQuiet(on: boolean): void {
    void this.rivals.update(
      on
        ? { quietFrom: DEFAULT_QUIET_HOURS.from, quietTo: DEFAULT_QUIET_HOURS.to }
        : { quietFrom: null, quietTo: null },
    );
  }

  protected changeQuiet(field: 'quietFrom' | 'quietTo', value: string): void {
    if (TIME.test(value)) void this.rivals.update({ [field]: value });
  }

  protected async revoke(): Promise<void> {
    const choice = await this.sheets.open<RivalRevokeChoice, RivalRevokeData>(RivalRevokeSheet, {
      label: this.translate.instant('settings.rivals.revokeSheet.title'),
      data: { connections: this.overview()?.rivals ?? null },
    }).result;
    if (choice === 'pause') {
      await this.rivals.update({ active: false });
      this.toasts.show(this.translate.instant('settings.rivals.paused'));
      return;
    }
    if (choice !== 'revoke') return;
    this.busy.set(true);
    try {
      await this.rivals.revoke();
      this.toasts.show(this.translate.instant('settings.rivals.revoked'));
    } catch {
      this.toasts.show(this.translate.instant('settings.rivals.revokeFailed'));
    } finally {
      this.busy.set(false);
    }
  }
}
