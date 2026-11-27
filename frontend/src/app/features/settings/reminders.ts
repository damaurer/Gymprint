import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { PushService } from '../../core/notifications/push.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService, daysFromMask, maskFromDays } from '../../core/settings/settings.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Field, Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import { IsoWeekday, Weekdays } from '../../shared/ui/form/weekdays';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { DevicesRow } from './devices-row';

/** Ortszeit `HH:mm` wie auf dem Server (`UserSettingsSyncHandler`). */
const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

/** Alle IANA-Zeitzonen des Browsers; ältere Browser kennen die Liste nicht, dann nur die aktuelle. */
function supportedZones(current: string | null): readonly string[] {
  const intl = Intl as { supportedValuesOf?: (key: string) => string[] };
  const zones = intl.supportedValuesOf?.('timeZone') ?? [];
  return current && !zones.includes(current) ? [current, ...zones] : zones;
}

/**
 * Gruppe „Erinnerungen“ unter Einstellungen (#92, docs/07 10.1, FA-NOTI-01 bis -04): Schalter „An Trainingstage
 * erinnern“ (beim ersten Mal mit dem Erlaubnisablauf aus #91), Wochentage als Chips, Uhrzeit über die Systemauswahl,
 * Zeitzone, „Test senden“, weitere Anlässe einzeln und die Zeile „Geräte“. Einstellungen gehen offline über die
 * Warteschlange; Zeitzone und Test brauchen eine Verbindung. Ohne Abonnement auf irgendeinem Gerät steht ein Hinweis,
 * dass Erinnerungen nicht ankommen können.
 */
@Component({
  selector: 'gp-reminder-settings',
  imports: [Button, Card, DevicesRow, Field, Input, OnlineOnly, Switch, TranslatePipe, Weekdays],
  template: `
    <gp-card class="rows">
      <gp-switch
        data-testid="reminders-enabled"
        [label]="'settings.reminders.enabled' | translate"
        [hint]="'settings.reminders.enabledHint' | translate"
        [value]="settings.reminderEnabled()"
        (valueChange)="toggle($event)"
      />
      @if (settings.reminderEnabled()) {
        @if (warning(); as key) {
          <p class="warning" role="status" data-testid="reminders-warning">{{ key | translate }}</p>
        }
        <gp-weekdays
          data-testid="reminders-days"
          [label]="'settings.reminders.days' | translate"
          [value]="days()"
          (valueChange)="changeDays($event)"
        />
        <gp-field
          [label]="'settings.reminders.time' | translate"
          [hint]="'settings.reminders.timeHint' | translate"
        >
          <input
            gpInput
            type="time"
            step="60"
            data-testid="reminders-time"
            [value]="settings.reminderTime()"
            (change)="changeTime($any($event.target).value)"
          />
        </gp-field>
        <gp-field
          [label]="'settings.reminders.zone' | translate"
          [hint]="
            (offline() ? 'settings.reminders.zoneOffline' : 'settings.reminders.zoneHint')
              | translate
          "
        >
          <select
            gpInput
            data-testid="reminders-zone"
            [disabled]="offline() || busy()"
            (change)="changeZone($any($event.target))"
          >
            @for (zone of zones(); track zone) {
              <option [value]="zone" [selected]="zone === zone$()">{{ zone }}</option>
            }
          </select>
        </gp-field>
        @if (push.status() === 'on') {
          <button
            gpButton="secondary"
            type="button"
            class="test"
            data-testid="reminders-test"
            gpOnlineOnly
            [disabled]="busy() || offline()"
            (click)="sendTest()"
          >
            {{ 'settings.devices.push.test' | translate }}
          </button>
        }
      }
    </gp-card>

    <gp-card class="rows">
      <h3 class="title">{{ 'settings.reminders.more' | translate }}</h3>
      <gp-switch
        data-testid="notify-plan-proposal"
        [label]="'settings.reminders.planProposal' | translate"
        [value]="settings.notifyPlanProposal()"
        (valueChange)="settings.update({ notifyPlanProposal: $event })"
      />
      <gp-switch
        data-testid="notify-proposal-expiring"
        [label]="'settings.reminders.proposalExpiring' | translate"
        [value]="settings.notifyProposalExpiring()"
        (valueChange)="settings.update({ notifyProposalExpiring: $event })"
      />
      <gp-switch
        data-testid="notify-coach-answer"
        [label]="'settings.reminders.coachAnswer' | translate"
        [value]="settings.notifyCoachAnswer()"
        (valueChange)="settings.update({ notifyCoachAnswer: $event })"
      />
    </gp-card>

    <gp-devices-row />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .rows {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .test {
      justify-self: start;
    }

    .warning {
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      border: 1px solid var(--gp-color-error);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ReminderSettings {
  protected readonly settings = inject(SettingsService);
  protected readonly push = inject(PushService);
  private readonly account = inject(AccountService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly busy = signal(false);
  /** Geräte mit Abonnement über alle Geräte der Person; `null` = unbekannt (offline, Fehler). */
  private readonly deviceCount = signal<number | null>(null);

  protected readonly days = computed(
    () => daysFromMask(this.settings.reminderDays()) as readonly IsoWeekday[],
  );
  protected readonly zone$ = computed(() => this.account.account()?.timeZone ?? null);
  protected readonly zones = computed(() => supportedZones(this.zone$()));

  /** Warum Erinnerungen nicht ankommen können; `null`, wenn nichts dagegen spricht. */
  protected readonly warning = computed(() => {
    if (this.settings.reminderDays() === 0) return 'settings.reminders.noDays';
    const status = this.push.status();
    if (this.deviceCount() === 0)
      return status === 'blocked'
        ? 'settings.reminders.blocked'
        : status === 'ios-install'
          ? 'settings.devices.push.iosInstall'
          : 'settings.reminders.noDevices';
    return null;
  });

  constructor() {
    // Geräteliste nur, wenn die Erinnerung an ist und eine Verbindung besteht; neu nach Änderungen am Gerät
    effect(() => {
      const enabled = this.settings.reminderEnabled();
      const offline = this.offline();
      this.push.status();
      if (!enabled || offline) return;
      untracked(() => void this.loadDevices());
    });
  }

  /** Einschalten fragt beim ersten Mal nach der Erlaubnis (Ablauf aus #91). */
  protected async toggle(enabled: boolean): Promise<void> {
    await this.settings.update({ reminderEnabled: enabled });
    if (!enabled || this.push.status() !== 'off' || this.offline()) return;
    this.busy.set(true);
    try {
      if ((await this.push.enable()) === 'on') this.toast('settings.devices.push.enabled');
    } catch {
      this.toast('settings.devices.failed');
    } finally {
      this.busy.set(false);
    }
  }

  protected changeDays(days: readonly IsoWeekday[]): void {
    void this.settings.update({ reminderDays: maskFromDays(days) });
  }

  protected changeTime(value: string): void {
    if (TIME.test(value) && value !== this.settings.reminderTime())
      void this.settings.update({ reminderTime: value });
  }

  protected async changeZone(select: HTMLSelectElement): Promise<void> {
    const zone = select.value;
    if (!zone || zone === this.zone$()) return;
    this.busy.set(true);
    try {
      await this.account.changeTimeZone(zone);
    } catch {
      // Die Auswahl zeigt sonst eine Zeitzone, die nicht gespeichert ist
      select.value = this.zone$() ?? '';
      this.toast('settings.devices.failed');
    } finally {
      this.busy.set(false);
    }
  }

  protected async sendTest(): Promise<void> {
    this.busy.set(true);
    try {
      const count = await this.push.sendTest();
      this.toast('settings.devices.push.testSent', { count });
    } catch {
      this.toast('settings.devices.failed');
    } finally {
      this.busy.set(false);
    }
  }

  private async loadDevices(): Promise<void> {
    try {
      this.deviceCount.set((await this.push.devices()).length);
    } catch {
      this.deviceCount.set(null);
    }
  }

  private toast(key: string, params?: Record<string, unknown>): void {
    this.toasts.show(this.translate.instant(key, params) as string);
  }
}
