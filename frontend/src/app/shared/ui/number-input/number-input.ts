import {
  ChangeDetectionStrategy,
  Component,
  booleanAttribute,
  DestroyRef,
  computed,
  inject,
  input,
  model,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { LocaleService } from '../../../core/i18n/locale.service';
import { Icon } from '../../icon/icon';

let nextId = 0;

/** Verzögerung bis zum Wiederholen bei langem Drücken und Takt danach (ms). */
const REPEAT_DELAY = 450;
const REPEAT_INTERVAL = 90;
/** Bild↑ und Bild↓ ändern um fünf Schritte (#34). */
const LARGE_STEP_FACTOR = 5;

/**
 * Große Zahleneingabe für Gewicht, Wiederholungen und Zeiten (docs/04 §6, Artboard „Training“).
 * Großer Wert mit kleiner Einheit, Plus und Minus als große Flächen, Antippen des Werts öffnet die
 * Zifferntastatur. Bedienung: Touch (auch langes Drücken), Tastatur (Pfeile, Bild↑/↓, Pos1/Ende),
 * Mausrad bei fokussiertem Feld und feinem Zeiger. Screenreader hören Wert und Einheit (spinbutton).
 */
@Component({
  selector: 'gp-number-input',
  imports: [Icon, TranslatePipe],
  templateUrl: './number-input.html',
  styleUrl: './number-input.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class.training]': 'training()',
    // Zeichen von Wert und Einheit: Die große Zahl im Training passt ihre Größe daran an (number-input.scss)
    '[style.--gp-number-chars]': 'display().length || 1',
    '[style.--gp-number-unit-chars]': 'unit().length',
  },
})
export class NumberInput {
  readonly label = input.required<string>();
  readonly unit = input.required<string>();
  readonly value = model.required<number>();
  readonly step = input(1);
  readonly min = input(0);
  readonly max = input(9999);
  /**
   * `duration`: Wert in Sekunden, Anzeige und Eingabe als „m:ss“ (Pausen, Zielzeiten); eine Zahl ohne Doppelpunkt
   * zählt als Sekunden.
   */
  readonly format = input<'number' | 'duration'>('number');
  /** Kompakt für Satzkarten (Artboard `Konfigurator`): Wert oben, Plus und Minus darunter, Beschriftung nur für Screenreader. */
  readonly compact = input(false, { transform: booleanAttribute });
  /** Aktiver Satz im Training: Wert mindestens 48 px groß (docs/04 §7), aus etwa 1,5 m lesbar. */
  readonly training = input(false, { transform: booleanAttribute });

  protected readonly id = `gp-number-input-${nextId++}`;
  protected readonly draft = signal<string | null>(null);

  private readonly language = inject(LocaleService).language;
  private readonly numbers = computed(
    () => new Intl.NumberFormat(this.language(), { maximumFractionDigits: 2, useGrouping: false }),
  );

  protected readonly formatted = computed(() => this.show(this.value()));
  /** Schritt für Plus/Minus; Zeiten in Sekunden („um 15 s“). */
  protected readonly formattedStep = computed(() => this.numbers().format(this.step()));
  protected readonly stepUnit = computed(() => (this.format() === 'duration' ? 's' : this.unit()));
  protected readonly display = computed(() => this.draft() ?? this.formatted());
  protected readonly valueText = computed(() => `${this.formatted()} ${this.unit()}`);
  protected readonly atMin = computed(() => this.value() <= this.min());
  protected readonly atMax = computed(() => this.value() >= this.max());

  private repeatTimeout?: ReturnType<typeof setTimeout>;
  private repeatInterval?: ReturnType<typeof setInterval>;
  private suppressClickUntil = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.stopRepeat());
  }

  /** Schritt per Klick, Tippen oder Tastatur auf Plus/Minus; nach langem Drücken nicht noch einmal. */
  protected onStepClick(direction: 1 | -1): void {
    if (Date.now() < this.suppressClickUntil) return;
    this.change(direction);
  }

  protected startRepeat(direction: 1 | -1, event: PointerEvent): void {
    if (event.button !== 0) return;
    this.stopRepeat();
    this.repeatTimeout = setTimeout(() => {
      this.repeatInterval = setInterval(() => this.change(direction), REPEAT_INTERVAL);
    }, REPEAT_DELAY);
  }

  protected stopRepeat(): void {
    if (this.repeatInterval) this.suppressClickUntil = Date.now() + 400;
    clearTimeout(this.repeatTimeout);
    clearInterval(this.repeatInterval);
    this.repeatTimeout = undefined;
    this.repeatInterval = undefined;
  }

  protected onKeydown(event: KeyboardEvent): void {
    const steps: Record<string, number> = {
      ArrowUp: 1,
      ArrowDown: -1,
      PageUp: LARGE_STEP_FACTOR,
      PageDown: -LARGE_STEP_FACTOR,
    };
    if (event.key in steps) {
      this.commit();
      this.change(steps[event.key]);
    } else if (event.key === 'Home') {
      this.draft.set(null);
      this.value.set(this.min());
    } else if (event.key === 'End') {
      this.draft.set(null);
      this.value.set(this.max());
    } else if (event.key === 'Enter') {
      this.commit();
    } else if (event.key === 'Escape') {
      this.draft.set(null);
    } else {
      return;
    }
    event.preventDefault();
  }

  /** Mausrad nur im fokussierten Feld und bei feinem Zeiger, damit die Seite sonst normal scrollt. */
  protected onWheel(event: WheelEvent): void {
    const input = event.currentTarget as HTMLElement;
    if (
      document.activeElement !== input ||
      !matchMedia('(pointer: fine)').matches ||
      event.deltaY === 0
    )
      return;
    event.preventDefault();
    this.commit();
    this.change(event.deltaY < 0 ? 1 : -1);
  }

  protected onInput(event: Event): void {
    this.draft.set((event.target as HTMLInputElement).value);
  }

  protected onFocus(event: FocusEvent): void {
    (event.target as HTMLInputElement).select();
  }

  /** Übernimmt die getippte Zahl; Komma und Punkt sind beide Dezimaltrennzeichen. */
  protected commit(): void {
    const draft = this.draft();
    this.draft.set(null);
    if (draft === null) return;
    const parsed = parseNumberInput(draft, this.format());
    if (parsed !== null) this.value.set(this.clamp(parsed));
  }

  private show(value: number): string {
    if (this.format() !== 'duration') return this.numbers().format(value);
    const seconds = Math.max(0, Math.round(value));
    return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
  }

  private change(steps: number): void {
    const next = this.clamp(this.value() + steps * this.step());
    this.value.set(next);
    // An der Grenze endet das Wiederholen, auch wenn pointerup ausbleibt
    if (next === this.min() || next === this.max()) this.stopRepeat();
  }

  private clamp(value: number): number {
    const rounded = Math.round(value * 100) / 100;
    return Math.min(this.max(), Math.max(this.min(), rounded));
  }
}

/**
 * Getippte Eingabe als Zahl; Komma und Punkt sind beide Dezimaltrennzeichen. Bei `duration` ist „1:30“ 90 Sekunden,
 * „1:02:00“ 3720 Sekunden. Ungültiges ergibt null.
 */
export function parseNumberInput(
  text: string,
  format: 'number' | 'duration' = 'number',
): number | null {
  const clean = text.replace(/\s/g, '').replace(',', '.');
  if (clean === '') return null;
  if (format === 'duration' && clean.includes(':')) {
    const parts = clean.split(':');
    if (parts.length > 3 || parts.some((part) => !/^\d+$/.test(part))) return null;
    return parts.reduce((total, part) => total * 60 + Number(part), 0);
  }
  const parsed = Number(clean);
  return Number.isFinite(parsed) ? parsed : null;
}
