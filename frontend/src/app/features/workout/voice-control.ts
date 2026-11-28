import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { LocaleService } from '../../core/i18n/locale.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { VoiceInterpreterService } from '../../core/voice/voice-interpreter.service';
import { VoicePackageService } from '../../core/voice/voice-package.service';
import { commandLanguage } from '../../core/voice/voice-protocol';
import { VoiceContext, VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { VoiceCommandsSheet } from './voice-commands-sheet';

/** Was die Mikrofonfläche zeigt. */
type MicView =
  | 'listening'
  | 'paused'
  | 'talk'
  | 'recording'
  | 'loading'
  | 'missing'
  | 'slow'
  | 'denied'
  | 'unsupported'
  | 'error';

/**
 * Mikrofonfläche im Training (docs/04 §5.7 Punkt 3b, FA-VOICE-01, #73): rechts neben „Satz abschließen“, mindestens
 * 64 px, „hört zu“ bzw. „pausiert“ als Text und Symbol; ein Tippen pausiert. Ist „Zuhören im Training“ aus, ist sie
 * eine Sprechtaste. Daneben das Fragezeichen für die Befehlsübersicht. Darüber der erkannte Text in großer Schrift
 * (nur, was der Vorfilter durchlässt); ohne Verbindung „Nur Grundbefehle“. Zugehört wird nur, solange `active` gilt
 * (Training läuft auf diesem Gerät) und die Seite sichtbar ist.
 */
@Component({
  selector: 'gp-voice-control',
  imports: [Button, Icon, TranslatePipe],
  template: `
    @if (voice.lastText(); as heard) {
      <p class="heard" data-testid="voice-text" aria-live="polite">{{ heard.text }}</p>
    }
    <div class="row">
      <button
        type="button"
        class="mic"
        data-testid="voice-mic"
        [attr.data-state]="view()"
        [class.on]="view() === 'listening' || view() === 'recording'"
        [class.speaking]="voice.speaking()"
        [attr.aria-pressed]="pressed()"
        [disabled]="disabled()"
        (click)="toggle()"
      >
        <gp-icon
          [name]="
            view() === 'listening' || view() === 'recording' || view() === 'talk'
              ? 'mic'
              : 'mic-off'
          "
        />
        <span class="label">{{ 'workout.voice.mic.' + view() | translate }}</span>
      </button>
      <button
        gpButton="icon"
        type="button"
        data-testid="voice-help"
        [attr.aria-label]="'workout.voice.help' | translate"
        (click)="openCommands()"
      >
        <gp-icon name="help" />
      </button>
    </div>
    @if (note(); as note) {
      <p class="note" data-testid="voice-note">{{ note | translate }}</p>
    }
  `,
  styles: `
    :host {
      display: grid;
      justify-items: end;
      gap: var(--gp-space-1);
    }

    .heard {
      max-width: 100%;
      margin: 0;
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-l);
      text-align: end;
      overflow-wrap: anywhere;
    }

    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
    }

    .mic {
      display: grid;
      place-items: center;
      align-content: center;
      gap: var(--gp-space-1);
      inline-size: var(--gp-voice-mic-size);
      block-size: var(--gp-voice-mic-size);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      cursor: pointer;
    }

    .mic.on {
      border-color: var(--gp-color-action);
      color: var(--gp-color-action-text);
      box-shadow: var(--gp-glow-action-soft);
    }

    .mic.speaking {
      animation: gp-voice-pulse 1.6s ease-in-out infinite;
    }

    .mic:disabled {
      cursor: default;
      opacity: 0.6;
    }

    .label {
      max-inline-size: calc(var(--gp-voice-mic-size) - var(--gp-space-2));
      text-align: center;
    }

    .note {
      margin: 0;
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
      text-align: end;
    }

    @keyframes gp-voice-pulse {
      50% {
        box-shadow: var(--gp-glow-action);
      }
    }

    @media (prefers-reduced-motion: reduce) {
      .mic.speaking {
        animation: none;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceControl {
  protected readonly voice = inject(VoiceRecognitionService);
  private readonly packages = inject(VoicePackageService);
  private readonly device = inject(DeviceSettingsService);
  private readonly interpreter = inject(VoiceInterpreterService);
  private readonly language = inject(LocaleService).language;
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);

  /** Übungen des Trainings für Anfangskontext und Vorfilter. */
  readonly exerciseNames = input.required<readonly string[]>();
  /** Training läuft auf diesem Gerät und ist nicht fertig. */
  readonly active = input.required<boolean>();

  private readonly context = computed<VoiceContext>(() => ({
    language: commandLanguage(this.device.voiceLanguage(), this.language()),
    exerciseNames: this.exerciseNames(),
  }));
  private readonly listenMode = computed(() => this.device.voiceListen());

  protected readonly view = computed<MicView>(() => {
    if (!this.voice.supported) return 'unsupported';
    if (!this.packages.installed()) return 'missing';
    if (this.device.voiceTooSlow()) return 'slow';
    const mic = this.voice.mic();
    if (mic === 'denied') return 'denied';
    if (this.voice.engine() === 'error' || mic === 'error') return 'error';
    if (this.listenMode()) {
      if (this.voice.paused()) return 'paused';
      if (this.voice.engine() === 'loading' || mic === 'starting') return 'loading';
      return 'listening';
    }
    if (mic === 'recording' && this.voice.mode() === 'record') return 'recording';
    if (this.voice.engine() === 'loading' || mic === 'starting') return 'loading';
    return 'talk';
  });
  protected readonly disabled = computed(() =>
    ['unsupported', 'missing', 'slow', 'loading'].includes(this.view()),
  );
  protected readonly pressed = computed(() => {
    const view = this.view();
    if (this.listenMode()) return view === 'paused' ? 'true' : 'false';
    return view === 'recording' ? 'true' : 'false';
  });
  protected readonly note = computed<string | null>(() => {
    switch (this.view()) {
      case 'missing':
        return 'workout.voice.note.missing';
      case 'slow':
        return 'workout.voice.note.slow';
      case 'denied':
        return 'workout.voice.note.denied';
      case 'unsupported':
        return 'workout.voice.note.unsupported';
      case 'error':
        return 'workout.voice.note.error';
    }
    // Offline, Trainer aus oder Modell zu langsam (#113)
    return this.interpreter.basicOnly() ? 'workout.voice.note.basic' : null;
  });

  constructor() {
    // Zuhören, solange das Training hier läuft und nicht pausiert ist; die Sichtbarkeit prüft der Dienst selbst
    effect(() => {
      const listen = this.active() && this.listenMode() && !this.voice.paused();
      const context = this.context();
      const active = this.active();
      untracked(() => {
        if (listen) this.voice.listen(context);
        // Außerhalb des Trainings (fertig) gibt auch eine offene Sprechtaste das Mikrofon frei
        else if (this.voice.mode() === 'listen' || (!active && this.voice.mode()))
          this.voice.stop();
      });
    });
    // Ohne Zuhören: erst beim Tippen laden dauert; der Worker startet deshalb schon mit dem Training
    effect(() => {
      if (this.active() && this.voice.available()) void untracked(() => this.voice.ensureEngine());
    });
    inject(DestroyRef).onDestroy(() => {
      this.voice.stop();
      // Der Text gehört zu diesem Training, nicht zum nächsten
      this.voice.lastText.set(null);
    });
  }

  protected toggle(): void {
    if (this.listenMode()) {
      this.voice.paused.update((paused) => !paused);
    } else if (this.voice.mic() === 'recording') {
      this.voice.stop();
    } else if (this.active()) {
      this.voice.record(this.context());
    }
  }

  protected openCommands(): void {
    this.sheets.open(VoiceCommandsSheet, {
      data: null,
      label: this.translate.instant('workout.voice.commands.title') as string,
    });
  }
}

/**
 * Kleines Mikrofonsymbol in der Kopfzeile des Trainings (docs/04 §5.7 Punkt 3b): zeigt, ob zugehört wird; ein Tippen
 * pausiert wie die Mikrofonfläche.
 */
@Component({
  selector: 'gp-voice-indicator',
  imports: [Button, Icon, TranslatePipe],
  template: `
    @if (shown()) {
      <button
        gpButton="icon"
        type="button"
        data-testid="voice-indicator"
        [attr.aria-pressed]="voice.paused() ? 'true' : 'false'"
        [attr.aria-label]="
          (voice.paused() ? 'workout.voice.indicator.paused' : 'workout.voice.indicator.listening')
            | translate
        "
        (click)="voice.paused.update((paused) => !paused)"
      >
        <gp-icon [name]="voice.paused() ? 'mic-off' : 'mic'" />
      </button>
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceIndicator {
  protected readonly voice = inject(VoiceRecognitionService);
  private readonly device = inject(DeviceSettingsService);
  protected readonly shown = computed(
    () =>
      this.voice.available() &&
      this.device.voiceListen() &&
      this.voice.mode() !== 'record' &&
      this.voice.mode() !== 'dictate',
  );
}

/**
 * Daumenzone mit Mikrofonfläche (#73): links die Hauptaktion des Trainings (Inhalt), rechts daneben die Fläche, wenn
 * Sprachbefehle an sind (docs/04 §5.7 Punkt 3b).
 */
@Component({
  selector: 'gp-voice-row',
  imports: [VoiceControl],
  template: `
    <div class="actions"><ng-content /></div>
    @if (shown()) {
      <gp-voice-control [exerciseNames]="exerciseNames()" [active]="active()" />
    }
  `,
  styles: `
    :host,
    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }

    :host(.voice) {
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: end;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.voice]': 'shown()' },
})
export class VoiceRow {
  readonly shown = input.required<boolean>();
  readonly exerciseNames = input.required<readonly string[]>();
  readonly active = input.required<boolean>();
}
