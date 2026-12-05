import { Injectable, computed, inject } from '@angular/core';

import { LocaleService } from '../i18n/locale.service';
import { PreferencesService } from '../preferences/preferences.service';
import { WeightUnit, kgToUnit } from './weight';

const MINUTE = 60;
const HOUR = 3600;
const DAY = 86_400;

/** Grenzen der relativen Zeitangaben in Sekunden; darüber steht das Datum. */
const RELATIVE_STEPS: readonly [number, number, Intl.RelativeTimeFormatUnit][] = [
  [MINUTE, 1, 'second'],
  [HOUR, MINUTE, 'minute'],
  [DAY, HOUR, 'hour'],
  [7 * DAY, DAY, 'day'],
];

export type DateStyle = 'short' | 'long' | 'year' | 'weekday' | 'time' | 'month' | 'day';

/**
 * Einheitliche Formate (#37) für Zahlen, Gewichte, Dauer, Distanz, Datum und relative Zeit.
 * Folgt Sprache und Gewichtseinheit sofort; alle Werte gehen über Intl, nie über eigene Trennzeichen.
 * In Vorlagen über die Pipes aus format.pipes.ts.
 */
@Injectable({ providedIn: 'root' })
export class FormatService {
  private readonly locale = inject(LocaleService);
  private readonly preferences = inject(PreferencesService);

  readonly language = this.locale.language;
  readonly weightUnit = this.preferences.weightUnit;

  private readonly formats = computed(() => {
    const lang = this.language();
    return {
      integer: new Intl.NumberFormat(lang, { maximumFractionDigits: 0 }),
      tenth: new Intl.NumberFormat(lang, { minimumFractionDigits: 0, maximumFractionDigits: 1 }),
      fixedTenth: new Intl.NumberFormat(lang, {
        minimumFractionDigits: 1,
        maximumFractionDigits: 1,
      }),
      relative: new Intl.RelativeTimeFormat(lang, { numeric: 'auto', style: 'short' }),
      dateShort: new Intl.DateTimeFormat(lang, { day: 'numeric', month: 'short' }),
      dateLong: new Intl.DateTimeFormat(lang, { weekday: 'long', day: 'numeric', month: 'long' }),
      dateYear: new Intl.DateTimeFormat(lang, { day: 'numeric', month: 'long', year: 'numeric' }),
      weekday: new Intl.DateTimeFormat(lang, { weekday: 'short' }),
      time: new Intl.DateTimeFormat(lang, { hour: '2-digit', minute: '2-digit' }),
      month: new Intl.DateTimeFormat(lang, { month: 'long', year: 'numeric' }),
      day: new Intl.DateTimeFormat(lang, { day: 'numeric' }),
      kcal: new Intl.NumberFormat(lang, { maximumFractionDigits: 0 }),
      grams: new Intl.NumberFormat(lang, { style: 'unit', unit: 'gram', maximumFractionDigits: 1 }),
      ml: new Intl.NumberFormat(lang, {
        style: 'unit',
        unit: 'milliliter',
        maximumFractionDigits: 0,
      }),
      liters: new Intl.NumberFormat(lang, {
        style: 'unit',
        unit: 'liter',
        maximumFractionDigits: 1,
      }),
    };
  });

  /** Zahl mit Tausendertrennzeichen der Sprache, höchstens `digits` Nachkommastellen. */
  number(value: number, digits = 0): string {
    if (digits === 0) return this.formats().integer.format(value);
    if (digits === 1) return this.formats().tenth.format(value);
    return new Intl.NumberFormat(this.language(), { maximumFractionDigits: digits }).format(value);
  }

  /**
   * Betrag aus Millionstel einer Währung (KI-Kosten, #254), z. B. „2,72 $“; Beträge unter 1 mit bis zu vier
   * Nachkommastellen, damit kleine Kosten nicht als 0,00 erscheinen.
   */
  money(micros: number, currency: string): string {
    const value = micros / 1_000_000;
    const small = value !== 0 && Math.abs(value) < 1;
    return new Intl.NumberFormat(this.language(), {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: small ? 4 : 2,
    }).format(value);
  }

  /** Betrag aus Cent (Abrechnung #255), immer mit zwei Nachkommastellen, z. B. „5,12 €“. */
  cents(cents: number, currency: string): string {
    return new Intl.NumberFormat(this.language(), {
      style: 'currency',
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(cents / 100);
  }

  /** Nur der Zahlenwert eines Gewichts in der gewählten Einheit, z. B. „82,5“. */
  weightValue(kg: number, unit: WeightUnit = this.weightUnit()): string {
    return this.formats().tenth.format(kgToUnit(kg, unit));
  }

  /** Gewicht mit Einheit: „82,5 kg“, „181.9 lb“; Volumen ohne Nachkommastelle über `number`. */
  weight(kg: number, unit: WeightUnit = this.weightUnit()): string {
    return `${this.weightValue(kg, unit)} ${unit}`;
  }

  /** Dauer: unter einer Minute „45 s“, sonst „5:30“, ab einer Stunde „1:05:30“. */
  duration(totalSeconds: number): string {
    const seconds = Math.max(0, Math.round(totalSeconds));
    if (seconds < MINUTE) return `${seconds} s`;
    const h = Math.floor(seconds / HOUR);
    const m = Math.floor((seconds % HOUR) / MINUTE);
    const s = seconds % MINUTE;
    const pad = (n: number) => String(n).padStart(2, '0');
    return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
  }

  /** Laufende Uhr (Gesamtzeit im Training): immer „m:ss“, ab einer Stunde „h:mm:ss“, also „0:05“ statt „5 s“. */
  clock(totalSeconds: number): string {
    const seconds = Math.max(0, Math.floor(totalSeconds));
    if (seconds < HOUR) {
      return `${Math.floor(seconds / MINUTE)}:${String(seconds % MINUTE).padStart(2, '0')}`;
    }
    return this.duration(seconds);
  }

  /** Strecke: unter 1 km in Metern („850 m“), sonst in km mit einer Nachkommastelle („5,2 km“). */
  distance(meters: number): string {
    // Erst auf ganze Meter runden, damit 999,6 m nicht als „1.000 m“ erscheint
    const rounded = Math.round(meters);
    if (Math.abs(rounded) < 1000) return `${this.formats().integer.format(rounded)} m`;
    return `${this.formats().fixedTenth.format(Math.round(rounded / 100) / 10)} km`;
  }

  /** Relativ zu jetzt: „vor 12 Min.“, „gestern“; ab einer Woche das Datum. */
  /** Energie „2.500 kcal“ (#93). */
  kcal(value: number): string {
    // „kilocalorie“ ist keine Einheit von `Intl`; das Zeichen „kcal“ ist in beiden Sprachen gleich
    return `${this.formats().kcal.format(value)}\u00a0kcal`;
  }

  /** Makronährstoffe „112,5 g“, höchstens eine Nachkommastelle (#93). */
  grams(value: number): string {
    return this.formats().grams.format(value);
  }

  /** Wasser: unter einem Liter „750 ml“, sonst „1,5 l“ (#93); `unit: 'ml'` erzwingt Milliliter. */
  water(ml: number, unit: 'auto' | 'ml' = 'auto'): string {
    if (unit === 'ml' || Math.abs(ml) < 1000) return this.formats().ml.format(ml);
    return this.formats().liters.format(ml / 1000);
  }

  relative(date: Date | string | number, now: Date = new Date()): string {
    const then = new Date(date);
    const diff = (then.getTime() - now.getTime()) / 1000;
    const abs = Math.abs(diff);
    for (const [limit, size, unit] of RELATIVE_STEPS) {
      if (abs < limit) {
        return this.formats().relative.format(Math.trunc(diff / size), unit);
      }
    }
    return this.date(then);
  }

  /**
   * Datum: `short` „12. Nov.“, `long` „Donnerstag, 12. November“, `year` „12. November 2026“ (z. B. Stand von
   * Hinweisen), `weekday` „Do“, `time` „18:42“, `month` „November 2026“ (Überschriften der Historie), `day` „12“.
   */
  date(date: Date | string | number, style: DateStyle = 'short'): string {
    const formats = this.formats();
    const format = {
      short: formats.dateShort,
      long: formats.dateLong,
      year: formats.dateYear,
      weekday: formats.weekday,
      time: formats.time,
      month: formats.month,
      day: formats.day,
    }[style];
    return format.format(new Date(date));
  }
}
