import {
  DestroyRef,
  Directive,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ChartFormat } from './chart';
import { nearestIndex, stepDecimals } from './chart-scale';

/** Breite vor der ersten Messung und in Umgebungen ohne Layout (Tests): schmalstes Smartphone abzüglich Rand. */
const FALLBACK_WIDTH = 320;

let nextId = 0;

/**
 * Gemeinsames Verhalten der Diagrammbausteine (#78, ADR 0051): Breite messen (gezeichnet wird in Bildpunkten,
 * `viewBox` = gemessene Breite, damit Schrift nicht mitskaliert), Werte formatieren und einen Eintrag auswählen
 * per Antippen, Wischen, Maus und Pfeiltasten. Die Auswahl erscheint als Text in der Wertanzeige über dem
 * Diagramm (`gp-chart-frame`), nie nur als Hover.
 */
@Directive()
export abstract class ChartBase {
  /** Name des Diagramms, zugleich Überschrift der Tabellenansicht. */
  readonly label = input.required<string>();
  /** Zusammenfassung in einem Satz für Screenreader (`role="img"`), z. B. „Zwölf Wochen, zwei unter dem Ziel“. */
  readonly summary = input.required<string>();
  /** Einheit hinter jedem Wert in Wertanzeige und Tabelle, z. B. „kg“ oder „min“. */
  readonly unit = input<string | null>(null);
  /** Zahlformat ohne Einheit; Standard `FormatService.number` mit höchstens einer Nachkommastelle. */
  readonly format = input<ChartFormat | null>(null);
  /** Überschrift der ersten Tabellenspalte, z. B. „Woche“. */
  readonly categoryLabel = input<string | null>(null);

  /** Ausgewählter Eintrag (Index) oder keiner. */
  readonly active = signal<number | null>(null);

  protected readonly hintId = `gp-chart-hint-${nextId++}`;
  protected readonly width = signal(FALLBACK_WIDTH);
  protected readonly formatService = inject(FormatService);
  protected readonly translate = inject(TranslateService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private pressed = false;

  protected readonly number = computed<ChartFormat>(
    () => this.format() ?? ((value: number) => this.formatService.number(value, 1)),
  );

  /**
   * Format der Achsenwerte bei Schrittweite `step`: das eigene Format, sonst so viele Nachkommastellen wie die
   * Schrittweite hat (0,25 statt gerundet 0,3).
   */
  protected tickFormat(step: number): ChartFormat {
    const digits = stepDecimals(step);
    return this.format() ?? ((value: number) => this.formatService.number(value, digits));
  }

  protected readonly category = computed(
    () => this.categoryLabel() ?? this.translate.instant('chart.category'),
  );

  constructor() {
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      const element = this.host.nativeElement;
      const measure = () => {
        const width = Math.floor(element.clientWidth);
        if (width > 0) this.width.set(width);
      };
      measure();
      if (typeof ResizeObserver === 'undefined') return;
      const observer = new ResizeObserver(measure);
      observer.observe(element);
      destroyRef.onDestroy(() => observer.disconnect());
    });
  }

  /** Wert mit Einheit für Wertanzeige und Tabelle; fehlende Werte als „kein Wert“. */
  protected valueText(value: number | null | undefined): string {
    if (value === null || value === undefined || !Number.isFinite(value)) {
      return this.translate.instant('chart.noValue');
    }
    const unit = this.unit();
    return unit ? `${this.number()(value)} ${unit}` : this.number()(value);
  }

  /** Anzahl der auswählbaren Einträge. */
  protected abstract count(): number;
  /** Mittelpunkte der Einträge in Bildpunkten des SVG (für Antippen und Wischen). */
  protected abstract centers(): readonly number[];
  /** Eintrag, der beim ersten Fokus ausgewählt wird; Standard ist der letzte. */
  protected initialIndex(): number {
    return this.count() - 1;
  }

  /** Pfeiltasten bewegen die Auswahl, Pos1 und Ende springen an die Ränder, Esc hebt sie auf. */
  protected onKeydown(event: KeyboardEvent): void {
    const count = this.count();
    if (!count) return;
    const current = this.active();
    const step = this.keyStep(event.key);
    let next: number | null;
    if (event.key === 'Escape') next = null;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = count - 1;
    else if (step !== 0) {
      next =
        current === null ? this.initialIndex() : Math.min(count - 1, Math.max(0, current + step));
    } else return;
    event.preventDefault();
    this.active.set(next);
  }

  /** Schrittweite einer Taste; das Kalenderraster ergänzt hoch und runter um eine Woche. */
  protected keyStep(key: string): number {
    if (key === 'ArrowRight') return 1;
    if (key === 'ArrowLeft') return -1;
    return 0;
  }

  protected onFocus(): void {
    if (this.active() === null && this.count()) this.active.set(this.initialIndex());
  }

  /** Antippen bzw. Klick wählt den nächsten Eintrag; gedrückt halten und waagerecht wischen verschiebt die Auswahl. */
  protected onPointerDown(event: PointerEvent): void {
    this.pressed = true;
    this.select(event);
  }

  protected onPointerMove(event: PointerEvent): void {
    // Maus: Auswahl folgt dem Zeiger; Finger und Stift nur, solange sie aufliegen (sonst scrollt die Seite).
    if (event.pointerType === 'mouse' || this.pressed) this.select(event);
  }

  protected onPointerUp(): void {
    this.pressed = false;
  }

  private select(event: PointerEvent): void {
    const target = event.currentTarget as Element | null;
    if (!target) return;
    const x = event.clientX - target.getBoundingClientRect().left;
    const index = nearestIndex(this.centers(), x);
    if (index >= 0) this.active.set(index);
  }
}
