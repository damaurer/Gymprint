/** Gemeinsame Typen der Diagrammbausteine (#78, ADR 0051). */

/** Ton einer Reihe: Töne der Akzentfarbe aus den Tokens `--gp-chart-1` bis `--gp-chart-3`. */
export type ChartTone = 1 | 2 | 3;

/** Datenreihe: ein Wert je Eintrag von `labels`, `null` für fehlende Werte (Lücke bzw. leere Säule). */
export interface ChartSeries {
  /** Eindeutiger Schlüssel (Tabellenspalte, Ein- und Ausblenden). */
  readonly key: string;
  /** Übersetzter Name für Legende, Wertanzeige und Tabelle. */
  readonly label: string;
  readonly values: readonly (number | null)[];
  /** Ton der Reihe; ohne Angabe nach Reihenfolge. */
  readonly tone?: ChartTone;
  /** Indizes hervorgehobener Punkte, z. B. Bestleistungen im Verlauf je Übung. */
  readonly highlights?: readonly number[];
}

/** Senkrechte Markierung an einem Eintrag, z. B. Wechsel der Programmversion. */
export interface ChartEvent {
  readonly index: number;
  /** Kurzbeschriftung im Diagramm, z. B. „Programm 2“. */
  readonly label: string;
}

/** Eintrag eines Rangbalkendiagramms. */
export interface RankItem {
  readonly key: string;
  readonly label: string;
  readonly value: number;
  /** Hinweis bei vernachlässigten Gruppen; der Balken erscheint gedämpft, der Text steht darunter. */
  readonly hint?: string | null;
}

/** Tag des Kalenderrasters: Kalendertag „JJJJ-MM-TT“ und Wert (z. B. Trainingsminuten). */
export interface CalendarDay {
  readonly date: string;
  readonly value: number;
}

/** Zahl ohne Einheit für Achsen, Wertanzeige und Tabelle; Standard ist `FormatService.number` mit einer Nachkommastelle. */
export type ChartFormat = (value: number) => string;

/** Zeile der Tabellenansicht: `key` plus je Spalte der fertig formatierte Text. */
export interface ChartRow {
  readonly key: string;
  readonly [column: string]: string;
}

export function toneOf(series: ChartSeries, index: number): ChartTone {
  return series.tone ?? (((index % 3) + 1) as ChartTone);
}
