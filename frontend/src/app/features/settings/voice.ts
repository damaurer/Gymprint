import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { VoicePackageService } from '../../core/voice/voice-package.service';
import { VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Switch } from '../../shared/ui/form/switch';
import type { VoiceLanguageSetting } from '../../core/settings/device-settings.service';
import { ChoiceOption, ChoiceRow } from './choice';

const MEGABYTE = 1_000_000;

/**
 * Sprachbefehle in der Gruppe Training (FA-VOICE-06a, -09, #73): ein/aus, „Zuhören im Training“ (Klärung #23 Punkt 4),
 * „Nur im WLAN laden“, „Sprache der Befehle“ und die Ansagen (FA-VOICE-07, #113) und das Sprachmodell mit Laden, Pausieren, Fortsetzen, Aktualisieren und Löschen. Alles gilt nur
 * für dieses Gerät. Beim ersten Einschalten fragt die App mit der Größe nach, bevor sie lädt.
 */
@Component({
  selector: 'gp-voice-settings',
  imports: [Button, ChoiceRow, Switch, TranslatePipe],
  template: `
    <gp-switch
      data-testid="settings-voice"
      [label]="'settings.voice.enabled' | translate"
      [hint]="enabledHint() | translate"
      [disabled]="!voice.supported || packages.state() === 'unavailable'"
      [value]="device.voiceEnabled() || asking()"
      (valueChange)="setEnabled($event)"
    />
    <gp-switch
      data-testid="settings-voice-listen"
      [label]="'settings.voice.listen' | translate"
      [hint]="'settings.voice.listenHint' | translate"
      [disabled]="!device.voiceEnabled()"
      [value]="device.voiceListen()"
      (valueChange)="device.voiceListen.set($event)"
    />
    <gp-switch
      data-testid="settings-voice-wifi"
      [label]="'settings.voice.wifiOnly' | translate"
      [hint]="
        (packages.knowsConnectionType
          ? 'settings.voice.wifiOnlyHint'
          : 'settings.voice.wifiUnknown'
        ) | translate
      "
      [value]="device.voiceWifiOnly()"
      (valueChange)="device.voiceWifiOnly.set($event)"
    />
    <gp-choice-row
      data-testid="settings-voice-language"
      [label]="'settings.voice.language' | translate"
      [hint]="'settings.voice.languageHint' | translate"
      [options]="languages()"
      [value]="device.voiceLanguage()"
      (valueChange)="device.voiceLanguage.set($event)"
    />
    <!-- Ansagen (FA-VOICE-07, #113): einzeln schaltbar, auch ohne geladenes Sprachmodell -->
    <gp-switch
      data-testid="settings-announce-rest"
      [label]="'settings.voice.announceRest' | translate"
      [hint]="'settings.voice.announceRestHint' | translate"
      [value]="device.announceRest()"
      (valueChange)="device.announceRest.set($event)"
    />
    <gp-switch
      data-testid="settings-announce-next"
      [label]="'settings.voice.announceNext' | translate"
      [hint]="'settings.voice.announceNextHint' | translate"
      [value]="device.announceNext()"
      (valueChange)="device.announceNext.set($event)"
    />
    <gp-switch
      data-testid="settings-announce-confirm"
      [label]="'settings.voice.announceConfirm' | translate"
      [hint]="'settings.voice.announceConfirmHint' | translate"
      [value]="device.announceConfirm()"
      (valueChange)="device.announceConfirm.set($event)"
    />
    <div class="model" data-testid="voice-model" [attr.data-state]="packages.state()">
      <div class="model-text">
        <span class="label">{{ 'settings.voice.model' | translate }}</span>
        <span class="status" aria-live="polite" data-testid="voice-model-status">{{
          status()
        }}</span>
      </div>
      @if (progressPercent(); as percent) {
        <progress
          class="bar"
          max="100"
          [value]="percent"
          [attr.aria-label]="'settings.voice.progress' | translate"
        ></progress>
      }
      <div class="actions">
        @switch (packages.state()) {
          @case ('downloading') {
            <button
              gpButton="secondary"
              type="button"
              data-testid="voice-pause"
              (click)="packages.pause()"
            >
              {{ 'settings.voice.pause' | translate }}
            </button>
          }
          @case ('waiting') {
            <button
              gpButton="secondary"
              type="button"
              data-testid="voice-pause"
              (click)="packages.pause()"
            >
              {{ 'settings.voice.cancelWait' | translate }}
            </button>
          }
          @case ('paused') {
            <button
              gpButton="secondary"
              type="button"
              data-testid="voice-resume"
              (click)="download()"
            >
              {{ 'settings.voice.resume' | translate }}
            </button>
          }
          @case ('absent') {
            <button
              gpButton="secondary"
              type="button"
              data-testid="voice-download"
              (click)="download()"
            >
              {{ 'settings.voice.download' | translate }}
            </button>
          }
          @case ('error') {
            <button
              gpButton="secondary"
              type="button"
              data-testid="voice-resume"
              (click)="download()"
            >
              {{ 'settings.voice.retry' | translate }}
            </button>
          }
        }
        @if (packages.updateAvailable() && packages.state() === 'ready') {
          <button
            gpButton="secondary"
            type="button"
            data-testid="voice-update"
            (click)="download()"
          >
            {{ 'settings.voice.update' | translate }}
          </button>
        }
        @if (packages.installed() || packages.state() === 'paused') {
          <button gpButton="text" type="button" data-testid="voice-delete" (click)="remove()">
            {{ 'settings.voice.delete' | translate }}
          </button>
        }
      </div>
      @if (device.voiceTooSlow() && packages.installed()) {
        <p class="note" data-testid="voice-slow">{{ 'settings.voice.slow' | translate }}</p>
      }
    </div>
  `,
  styles: `
    :host {
      display: contents;
    }

    .model {
      display: grid;
      gap: var(--gp-space-2);
      padding-block: var(--gp-space-2);
    }

    .model-text {
      display: grid;
      gap: var(--gp-space-1);
    }

    .label {
      font: var(--gp-text-body);
    }

    .status,
    .note {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .bar {
      inline-size: 100%;
      block-size: var(--gp-space-2);
      accent-color: var(--gp-color-action);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceSettings {
  protected readonly device = inject(DeviceSettingsService);
  protected readonly packages = inject(VoicePackageService);
  protected readonly voice = inject(VoiceRecognitionService);
  private readonly confirm = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);

  /** Während der Rückfrage steht der Schalter auf „an“; Abbrechen stellt ihn zurück. */
  protected readonly asking = signal(false);

  protected readonly languages = computed<readonly ChoiceOption<VoiceLanguageSetting>[]>(() => {
    this.format.language();
    return (['auto', 'de', 'en'] as const).map((value) => ({
      value,
      label: this.t(`settings.voice.languageOption.${value}`),
    }));
  });

  protected readonly enabledHint = computed(() => {
    if (!this.voice.supported) return 'settings.voice.unsupported';
    if (this.packages.state() === 'unavailable') return 'settings.voice.unavailable';
    return 'settings.voice.enabledHint';
  });

  protected readonly progressPercent = computed(() => {
    const state = this.packages.state();
    const progress = this.packages.progress();
    if (!progress || !progress.total || !['downloading', 'paused', 'waiting'].includes(state))
      return null;
    // 0 würde den Balken ausblenden; ein angefangener Download zeigt mindestens 1 %
    return Math.max(1, Math.floor((progress.loaded / progress.total) * 100));
  });

  protected readonly status = computed(() => {
    const state = this.packages.state();
    const progress = this.packages.progress();
    const size = this.packages.size();
    const values = {
      size: size === null ? '…' : this.megabytes(size),
      loaded: this.megabytes(progress?.loaded ?? 0),
      total: this.megabytes(progress?.total ?? size ?? 0),
    };
    return this.translate.instant(`settings.voice.state.${state}`, values) as string;
  });

  /** Einschalten fragt einmal nach, ob das Modell geladen werden soll; ohne Zustimmung bleibt es aus. */
  protected async setEnabled(enabled: boolean): Promise<void> {
    if (!enabled) {
      this.device.voiceEnabled.set(false);
      return;
    }
    if (this.packages.installed()) {
      this.device.voiceEnabled.set(true);
      return;
    }
    this.asking.set(true);
    const confirmed = await this.askDownload().finally(() => this.asking.set(false));
    if (confirmed) {
      this.device.voiceEnabled.set(true);
      void this.packages.download();
    }
  }

  protected async download(): Promise<void> {
    if (
      !this.packages.installed() &&
      this.packages.state() === 'absent' &&
      !(await this.askDownload())
    )
      return;
    void this.packages.download();
  }

  protected async remove(): Promise<void> {
    const confirmed = await this.confirm.confirm({
      title: this.t('settings.voice.deleteTitle'),
      message: this.t('settings.voice.deleteMessage'),
      confirmLabel: this.t('settings.voice.delete'),
      danger: true,
    });
    if (!confirmed) return;
    this.device.voiceEnabled.set(false);
    this.voice.stop();
    await this.packages.remove();
  }

  private async askDownload(): Promise<boolean> {
    if (!this.packages.remote()) await this.packages.refresh();
    const size = this.packages.size();
    return this.confirm.confirm({
      title: this.t('settings.voice.askTitle'),
      message: this.t(
        this.device.voiceWifiOnly() ? 'settings.voice.askMessageWifi' : 'settings.voice.askMessage',
        {
          size: size === null ? '…' : this.megabytes(size),
        },
      ),
      confirmLabel: this.t('settings.voice.download'),
    });
  }

  private megabytes(bytes: number): string {
    return this.format.number(bytes / MEGABYTE, 0);
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
