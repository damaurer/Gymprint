import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { ProgramService } from '../../core/program/program.service';
import { RivalService } from '../../core/rivals/rival.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { SettingsService, UNDO_SECONDS, UndoSeconds } from '../../core/settings/settings.service';
import { Icon } from '../../shared/icon/icon';
import { InstallHint } from '../../shared/install/install-hint';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';
import { AccountSettings } from './account';
import { PasskeySettings } from './passkey';
import { AppearanceSettings } from './appearance';
import { ChoiceOption, ChoiceRow } from './choice';
import { DangerSettings } from './danger';
import { DataSettings } from './data';
import { GymSettings } from './gym';
import { HelpSettings } from './help';
import { ImportSettings } from './import';
import { InvitationSettings } from './invitations';
import { ReminderSettings } from './reminders';
import { StatisticsSettings } from './statistics';
import { VoiceSettings } from './voice';

/**
 * Einstellungen nach Artboard `Einstellungen` (docs/04 §5.12, #51): gruppierte Liste, ab Tablet in
 * Spalten. Erinnerungen seit #92, Kontrahenten (Zeile zu `/settings/rivals`) seit #115.
 * Schalter rechts, Auswahlen als Sheet. Alles außer Konto, Einladungen, Kennzahlen und Konto löschen
 * geht auch offline; Änderungen laufen über die Warteschlange auf alle Geräte. Datenexport und
 * Gefahrenbereich seit #52, Import einer Sicherung seit #94.
 */
@Component({
  selector: 'gp-settings',
  imports: [
    AccountSettings,
    AppearanceSettings,
    Card,
    ChoiceRow,
    DangerSettings,
    DataSettings,
    GymSettings,
    HelpSettings,
    Icon,
    ImportSettings,
    InstallHint,
    InvitationSettings,
    PasskeySettings,
    ReminderSettings,
    RouterLink,
    StatisticsSettings,
    Switch,
    TranslatePipe,
    VoiceSettings,
  ],
  template: `
    <div class="groups">
      <section class="group" aria-labelledby="settings-statistics">
        <h2 id="settings-statistics" class="gp-sr-only">
          {{ 'settings.groups.statistics' | translate }}
        </h2>
        <gp-statistics-settings />
      </section>

      <section class="group" aria-labelledby="settings-reminders">
        <h2 id="settings-reminders" class="group-title">
          {{ 'settings.groups.reminders' | translate }}
        </h2>
        <gp-reminder-settings />
      </section>

      <section class="group" aria-labelledby="settings-coach">
        <h2 id="settings-coach" class="group-title ai">
          {{ 'settings.groups.coach' | translate }}
        </h2>
        <gp-card class="rows">
          <a class="row" routerLink="/profile" data-testid="settings-profile">
            <span class="text">
              <span class="label">{{ 'settings.coach.profile' | translate }}</span>
              <span class="hint">{{ 'settings.coach.profileHint' | translate }}</span>
            </span>
            <gp-icon name="chevron-right" />
          </a>
          <gp-switch
            data-testid="settings-ai"
            [label]="'settings.coach.enabled' | translate"
            [hint]="'settings.coach.enabledHint' | translate"
            [value]="settings.aiEnabled()"
            (valueChange)="settings.update({ aiEnabled: $event })"
          />
          <gp-switch
            data-testid="settings-program-auto"
            [label]="'settings.coach.programAuto' | translate"
            [hint]="'settings.coach.programAutoHint' | translate"
            [value]="programs.settings()?.autoUpdate ?? false"
            (valueChange)="programs.setAutoUpdate($event)"
          />
          <a class="row" routerLink="/settings/ai-usage" data-testid="settings-usage">
            <span class="text">
              <span class="label">{{ 'settings.coach.usage' | translate }}</span>
              <span class="hint">{{ 'settings.coach.usageHint' | translate }}</span>
            </span>
            <gp-icon name="chevron-right" />
          </a>
        </gp-card>
      </section>

      <section class="group" aria-labelledby="settings-training">
        <h2 id="settings-training" class="group-title">
          {{ 'settings.groups.training' | translate }}
        </h2>
        <gp-card class="rows">
          <gp-switch
            [label]="'settings.training.effort' | translate"
            [hint]="'settings.training.effortHint' | translate"
            [value]="settings.logEffort()"
            (valueChange)="settings.update({ logEffort: $event })"
          />
          <gp-switch
            [label]="'settings.training.note' | translate"
            [value]="settings.logNote()"
            (valueChange)="settings.update({ logNote: $event })"
          />
          <gp-choice-row
            [label]="'settings.training.undo' | translate"
            [options]="undoOptions()"
            [value]="settings.undoSeconds()"
            (valueChange)="settings.update({ undoSeconds: $event })"
          />
          <gp-switch
            data-testid="settings-vibration"
            [label]="'settings.training.vibration' | translate"
            [hint]="'settings.training.vibrationHint' | translate"
            [value]="device.vibration()"
            (valueChange)="device.vibration.set($event)"
          />
          <gp-switch
            data-testid="settings-rest-sound"
            [label]="'settings.training.restSound' | translate"
            [hint]="'settings.training.restSoundHint' | translate"
            [value]="device.restSound()"
            (valueChange)="device.restSound.set($event)"
          />
          <gp-voice-settings />
        </gp-card>
      </section>

      <section class="group" aria-labelledby="settings-gym">
        <h2 id="settings-gym" class="group-title">{{ 'settings.groups.gym' | translate }}</h2>
        <gp-gym-settings />
      </section>

      <section class="group" aria-labelledby="settings-rivals">
        <h2 id="settings-rivals" class="group-title">
          {{ 'settings.groups.rivals' | translate }}
        </h2>
        <gp-card class="rows">
          <a class="row" routerLink="/settings/rivals" data-testid="settings-rivals">
            <span class="text">
              <span class="label">{{ 'settings.rivals.row' | translate }}</span>
              <span class="hint">{{
                'settings.rivals.status.' + rivals.status() | translate
              }}</span>
            </span>
            <gp-icon name="chevron-right" />
          </a>
        </gp-card>
      </section>

      <section class="group" aria-labelledby="settings-app">
        <h2 id="settings-app" class="group-title">{{ 'settings.groups.app' | translate }}</h2>
        <gp-appearance-settings />
        <gp-install-hint showStatus />
        <gp-data-settings />
        <gp-import-settings />
      </section>

      <section class="group" aria-labelledby="settings-account">
        <h2 id="settings-account" class="group-title">
          {{ 'settings.groups.account' | translate }}
        </h2>
        <gp-account-settings />
        <gp-passkey-settings />
        <gp-invitation-settings />
      </section>

      <section class="group" aria-labelledby="settings-help">
        <h2 id="settings-help" class="group-title">{{ 'settings.groups.help' | translate }}</h2>
        <gp-help-settings [appVersion]="appVersion()" />
      </section>

      <section class="group" aria-labelledby="settings-danger">
        <h2 id="settings-danger" class="group-title danger">
          {{ 'settings.groups.danger' | translate }}
        </h2>
        <gp-danger-settings />
      </section>
    </div>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .groups {
      columns: 1;
      column-gap: var(--gp-space-6);
    }

    @include bp.from(bp.$large) {
      .groups {
        columns: 2;
      }
    }

    @include bp.from(bp.$xlarge) {
      .groups {
        columns: 3;
      }
    }

    .group {
      display: grid;
      gap: var(--gp-space-3);
      margin-block-end: var(--gp-space-6);
      break-inside: avoid;
    }

    .group-title {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .group-title.ai {
      color: var(--gp-color-ai-text);
    }

    .group-title.danger {
      color: var(--gp-color-error-text);
    }

    .rows {
      display: grid;
      gap: var(--gp-space-2);
    }

    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .row gp-icon {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Settings {
  protected readonly settings = inject(SettingsService);
  protected readonly device = inject(DeviceSettingsService);
  /** Programm-Aktualisierung „Automatisch nach Leistung“ (#109, Benutzerhandbuch 10.1), dieselbe wie auf `Programm`. */
  protected readonly programs = inject(ProgramService);
  protected readonly rivals = inject(RivalService);
  private readonly account = inject(AccountService);
  private readonly translate = inject(TranslateService);
  private readonly language = inject(LocaleService).language;

  protected readonly appVersion = computed(() => this.account.account()?.appVersion ?? null);

  protected readonly undoOptions = computed<readonly ChoiceOption<UndoSeconds>[]>(() => {
    this.language();
    return UNDO_SECONDS.map((seconds) => ({
      value: seconds,
      label: this.translate.instant('settings.training.undoSeconds', { seconds }) as string,
    }));
  });
}
