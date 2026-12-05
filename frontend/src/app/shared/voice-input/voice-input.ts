import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import {
  DictationContext,
  DictationService,
  DictationView,
} from '../../core/voice/dictation.service';
import { Icon } from '../icon/icon';
import { Button } from '../ui/button/button';

let nextId = 0;

/**
 * Mikrofon eines Eingabefelds in Chat und Erstgespräch (#114, ADR 0087, Benutzerhandbuch 2.4 und 7.1): Antippen
 * startet die Aufnahme, die Schaltfläche wird zur Stopp-Taste; danach steht der erkannte Text über `transcribed` im
 * Eingabefeld und geht erst mit „Senden“ an den Trainer (FA-AI-12). Ohne Modell bietet das Antippen den Download an,
 * auf zu langsamen Geräten fehlt das Mikrofon (Hinweis in {@link VoiceInputStatus}). Anzeige „HÖRT ZU · 0:07“ mit
 * Pegel und Hinweise stehen in `gp-voice-input-status` mit `[for]` auf diese Komponente.
 */
@Component({
  selector: 'gp-voice-input',
  exportAs: 'gpVoiceInput',
  imports: [Button, Icon, TranslatePipe],
  template: `
    @if (shown()) {
      <button
        gpButton="icon"
        type="button"
        class="mic"
        data-testid="voice-input"
        [attr.data-state]="view()"
        [class.recording]="view() === 'recording'"
        [attr.aria-pressed]="view() === 'recording' ? 'true' : 'false'"
        [attr.aria-busy]="view() === 'starting' || view() === 'transcribing' ? 'true' : null"
        [attr.aria-label]="'voiceInput.button.' + buttonKey() | translate"
        [disabled]="disabledButton()"
        (click)="toggle()"
      >
        <gp-icon [name]="view() === 'recording' ? 'stop' : 'mic'" />
      </button>
    }
  `,
  styles: `
    :host {
      display: contents;
    }

    .mic.recording {
      border-color: var(--gp-color-action);
      color: var(--gp-color-action-text);
      box-shadow: var(--gp-glow-action-soft);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceInput {
  protected readonly dictation = inject(DictationService);

  /** Sprache und Begriffe des Kontexts (Anfangskontext für Whisper). */
  readonly context = input.required<DictationContext>();
  /** Eingabe gerade nicht möglich (z. B. Antwort läuft). */
  readonly disabled = input(false);
  /** Erkannter Text; die Seite setzt ihn ins Eingabefeld und sendet nie selbst. */
  readonly transcribed = output<string>();

  readonly id = `voice-input-${nextId++}`;
  /** Zuletzt nichts verstanden (bis zur nächsten Aufnahme). */
  readonly nothingHeard = signal(false);

  /** Ansicht für dieses Eingabefeld: laufende Aufnahmen anderer Felder zählen hier als „bereit“. */
  readonly view = computed<DictationView>(() => {
    const view = this.dictation.view();
    const mine = this.dictation.owner() === this.id;
    if (!mine && (view === 'starting' || view === 'recording' || view === 'transcribing'))
      return 'idle';
    return view;
  });
  readonly busyElsewhere = computed(() => {
    const view = this.dictation.view();
    return (
      this.dictation.owner() !== this.id &&
      (view === 'starting' || view === 'recording' || view === 'transcribing')
    );
  });
  protected readonly shown = computed(() => !['hidden', 'slow'].includes(this.view()));
  protected readonly buttonKey = computed(() => {
    switch (this.view()) {
      case 'missing':
        return 'download';
      case 'downloading':
        return 'downloading';
      case 'recording':
        return 'stop';
      case 'starting':
        return 'starting';
      case 'transcribing':
        return 'transcribing';
      default:
        return 'start';
    }
  });
  protected readonly disabledButton = computed(
    () =>
      this.busyElsewhere() ||
      this.view() === 'downloading' ||
      this.view() === 'transcribing' ||
      (this.disabled() && this.view() !== 'recording' && this.view() !== 'starting'),
  );

  constructor() {
    this.dictation
      .textsFor(this.id)
      .pipe(takeUntilDestroyed())
      .subscribe((text) => {
        this.nothingHeard.set(!text);
        if (text) this.transcribed.emit(text);
      });
    inject(DestroyRef).onDestroy(() => this.dictation.cancel(this.id));
  }

  /** Startet bzw. beendet die Aufnahme (Antippen, `M`, Strg+M, langes Drücken der KI-Schaltfläche). */
  toggle(): void {
    if (this.busyElsewhere() || this.view() === 'transcribing') return;
    if (this.disabled() && this.view() !== 'recording' && this.view() !== 'starting') return;
    this.nothingHeard.set(false);
    void this.dictation.toggle(this.id, this.context());
  }

  /** Stand des Sprachpakets bekannt (erst dann lässt sich entscheiden, ob es ein Mikrofon gibt). */
  readonly settled = this.dictation.settled;

  /** Startet die Aufnahme, wenn möglich (langes Drücken der KI-Schaltfläche); ohne Modell das Download-Angebot. */
  start(): void {
    if (['idle', 'denied', 'error', 'missing'].includes(this.view())) this.toggle();
  }
}

/**
 * Zeile über dem Eingabefeld zur Spracheingabe (#114): „HÖRT ZU · 0:07“ mit Pegelbalken, „Wird umgewandelt …“,
 * Fortschritt des Modell-Downloads und Hinweise (Gerät zu langsam, Mikrofon blockiert, nichts verstanden).
 */
@Component({
  selector: 'gp-voice-input-status',
  imports: [TranslatePipe],
  template: `
    @switch (state()) {
      @case ('recording') {
        <p class="status listening" data-testid="voice-input-status">
          <span class="level" aria-hidden="true"
            ><span class="fill" [style.transform]="'scaleX(' + level() + ')'"></span
          ></span>
          <span>{{ 'voiceInput.listening' | translate: { time: time() } }}</span>
        </p>
      }
      @case ('transcribing') {
        <p class="status" data-testid="voice-input-status" role="status">
          {{ 'voiceInput.transcribing' | translate }}
        </p>
      }
      @case ('downloading') {
        <p class="status" data-testid="voice-input-status">
          {{ 'voiceInput.downloading' | translate: { percent: dictation.downloadPercent() } }}
        </p>
      }
      @case ('slow') {
        <p class="status note" data-testid="voice-input-note">
          {{ 'voiceInput.slow' | translate }}
        </p>
      }
      @case ('denied') {
        <p class="status note" data-testid="voice-input-note" role="alert">
          {{ 'voiceInput.denied' | translate }}
        </p>
      }
      @case ('error') {
        <p class="status note" data-testid="voice-input-note" role="alert">
          {{ 'voiceInput.error' | translate }}
        </p>
      }
      @case ('nothing') {
        <p class="status note" data-testid="voice-input-note" role="status">
          {{ 'voiceInput.nothing' | translate }}
        </p>
      }
    }
    <p class="gp-sr-only" aria-live="polite">{{ announcement() | translate }}</p>
  `,
  styles: `
    :host {
      display: block;
    }

    .status {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .listening {
      color: var(--gp-color-action-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .note {
      color: var(--gp-color-text-muted);
    }

    .level {
      flex: 0 0 auto;
      inline-size: calc(var(--gp-space-8) * 2);
      block-size: var(--gp-space-1);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-outline);
      overflow: hidden;
    }

    .fill {
      display: block;
      block-size: 100%;
      background: var(--gp-color-action);
      transform-origin: left center;
      transition: transform 100ms linear;
    }

    @media (prefers-reduced-motion: reduce) {
      .fill {
        transition: none;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class VoiceInputStatus {
  protected readonly dictation = inject(DictationService);
  private readonly format = inject(FormatService);

  /** Das Mikrofon, zu dem diese Zeile gehört. */
  readonly for = input.required<VoiceInput>();

  protected readonly state = computed(() => {
    const input = this.for();
    const view = input.view();
    if (view === 'idle' && input.nothingHeard()) return 'nothing';
    return view;
  });
  protected readonly level = computed(() => this.dictation.level().toFixed(2));
  protected readonly time = computed(() => this.format.clock(this.dictation.elapsed()));
  /** Für Screenreader: Beginn der Aufnahme und Ende, nicht jede Sekunde. */
  protected readonly announcement = computed(() => {
    const state = this.state();
    if (state === 'recording') return 'voiceInput.live.recording';
    if (state === 'transcribing') return 'voiceInput.transcribing';
    return '';
  });
}
