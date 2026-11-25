import { BreakpointObserver } from '@angular/cdk/layout';
import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  Directive,
  TemplateRef,
  booleanAttribute,
  computed,
  contentChildren,
  inject,
  input,
  output,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

/** Spalte einer Tabelle; die erste Spalte benennt die Zeile (Zeilenkopf, Kartentitel). */
export interface DataColumn {
  readonly key: string;
  /** Übersetzte Spaltenüberschrift. */
  readonly label: string;
  /** Zahlen und Zeitpunkte rechtsbündig mit Ziffern gleicher Breite. */
  readonly numeric?: boolean;
}

/** Kontext einer Zellvorlage: `let-row` ist die Zeile. */
export interface DataCellContext<T> {
  readonly $implicit: T;
}

/** Eigene Darstellung einer Spalte: `<ng-template gpCell="status" let-row>…</ng-template>`. */
@Directive({ selector: 'ng-template[gpCell]' })
export class DataCell<T = unknown> {
  readonly key = input.required<string>({ alias: 'gpCell' });
  readonly template = inject<TemplateRef<DataCellContext<T>>>(TemplateRef);
}

/** Ab dieser Breite eine Tabelle, darunter Karten (Haltepunkt M, docs/04 §3). */
const TABLE_FROM = '(min-width: 600px)';

/**
 * Tabelle mit Karten auf dem Smartphone (docs/04 §5.20, ADR 0009): ab Stufe M eine echte <table> mit
 * Spalten- und Zeilenköpfen, darunter eine Kartenliste, in der jede Zeile eine Karte mit Titel und
 * Feldern ist. Zwei Darstellungen statt umgebauter Tabellenzellen, weil Browser einer Tabelle mit
 * geänderter `display`-Eigenschaft die Rollen entziehen. Mit `selectable` wird der Zeilentitel eine
 * Schaltfläche, die `rowSelect` auslöst; die gewählte Zeile trägt `aria-current`.
 */
@Component({
  selector: 'gp-data-table',
  imports: [NgTemplateOutlet],
  templateUrl: './data-table.html',
  styleUrl: './data-table.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DataTable<T> {
  /** Übersetzte Beschriftung für Screenreader (Tabellenüberschrift bzw. Name der Liste). */
  readonly caption = input.required<string>();
  readonly columns = input.required<readonly DataColumn[]>();
  readonly rows = input.required<readonly T[]>();
  /** Eindeutiger Schlüssel je Zeile (für `@for` und die Auswahl). */
  readonly rowKey = input.required<(row: T) => string>();
  readonly selectable = input(false, { transform: booleanAttribute });
  readonly selectedKey = input<string | null>(null);
  readonly rowSelect = output<T>();

  private readonly cells = contentChildren(DataCell);

  protected readonly table = toSignal(
    inject(BreakpointObserver)
      .observe(TABLE_FROM)
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  protected readonly head = computed(() => this.columns()[0]);
  protected readonly rest = computed(() => this.columns().slice(1));
  protected readonly templates = computed(
    () => new Map(this.cells().map((cell) => [cell.key(), cell.template])),
  );

  protected text(row: T, key: string): string {
    const value = (row as Record<string, unknown>)[key];
    return value === null || value === undefined ? '' : String(value);
  }

  protected context(row: T): DataCellContext<T> {
    return { $implicit: row };
  }

  protected isSelected(row: T): boolean {
    return this.selectedKey() !== null && this.rowKey()(row) === this.selectedKey();
  }
}
