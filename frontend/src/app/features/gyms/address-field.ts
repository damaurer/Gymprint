import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  input,
  model,
  output,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, debounceTime, of, switchMap } from 'rxjs';

import {
  GeoAddress,
  GeoLocation,
  GeocodingService,
  MIN_SUGGEST_LENGTH,
} from '../../core/gyms/geocoding.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Field, Input } from '../../shared/ui/form/field';

/** Entprellung der Eingabe (docs/02 §3.7.11). */
export const SUGGEST_DEBOUNCE_MS = 300;

/** Nach einem Ausfall (503, 429, keine Verbindung) so lange keine Vorschläge anfragen. */
export const SUGGEST_PAUSE_MS = 30_000;

let nextId = 0;

/**
 * Adressfeld für das Anlegen eines Gyms (#81, Screen `GymNameOrt`, FA-GYM-25): Während der Eingabe erscheinen ab drei
 * Zeichen, 300 ms entprellt, Adressvorschläge aus OpenStreetMap; eine neue Eingabe bricht die überholte Anfrage ab.
 * Bedienung als Combobox (WAI-ARIA 1.2): Pfeiltasten wählen, Enter übernimmt, Escape schließt. Unter der Liste steht
 * die Quellenangabe „© OpenStreetMap-Mitwirkende“ (ODbL).
 *
 * Die Eingabe von Hand geht immer: Offline gibt es nur freie Eingabe mit Hinweis; fällt die Geokodierung aus, bleibt
 * die Liste still weg und das Feld pausiert die Anfragen kurz.
 */
@Component({
  selector: 'gp-address-field',
  imports: [Field, Input, TranslatePipe],
  template: `
    <gp-field [label]="label()" [hint]="hint()" [error]="error()" [required]="required()">
      <input
        gpInput
        type="text"
        role="combobox"
        autocomplete="off"
        aria-autocomplete="list"
        [attr.aria-expanded]="open()"
        [attr.aria-controls]="listId"
        [attr.aria-activedescendant]="activeId()"
        [value]="value()"
        (input)="typed($any($event.target).value)"
        (keydown)="key($event)"
        (blur)="close()"
      />
    </gp-field>
    @if (open()) {
      <div class="popup">
        <ul
          class="options"
          role="listbox"
          [id]="listId"
          [attr.aria-label]="'gyms.address.suggestions' | translate"
        >
          @for (suggestion of suggestions(); track $index) {
            <!-- Tastatur über das Eingabefeld (aria-activedescendant); Optionen bleiben ohne Fokus (WAI-ARIA Combobox) -->
            <!-- eslint-disable-next-line @angular-eslint/template/click-events-have-key-events, @angular-eslint/template/interactive-supports-focus -->
            <li
              class="option"
              role="option"
              [id]="optionId($index)"
              [class.active]="$index === active()"
              [attr.aria-selected]="$index === active()"
              (mousedown)="$event.preventDefault()"
              (click)="pick(suggestion)"
            >
              <span class="primary">{{ primary(suggestion) }}</span>
              @if (secondary(suggestion); as rest) {
                <span class="gp-sr-only">, </span>
                <span class="secondary">{{ rest }}</span>
              }
            </li>
          }
        </ul>
        <p class="attribution">{{ 'gyms.address.attribution' | translate }}</p>
      </div>
    }
    <span class="gp-sr-only" aria-live="polite">{{ announcement() }}</span>
  `,
  styles: `
    :host {
      display: block;
      position: relative;
    }

    .popup {
      position: absolute;
      inset-inline: 0;
      z-index: 10;
      margin-top: var(--gp-space-1);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      overflow: hidden;
    }

    .options {
      margin: 0;
      padding: var(--gp-space-1) 0;
      list-style: none;
    }

    .option {
      display: grid;
      gap: var(--gp-space-1);
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-2) var(--gp-space-3);
      cursor: pointer;
    }

    .option.active,
    .option:hover {
      background: var(--gp-color-surface-alt);
    }

    .primary {
      font-weight: 600;
    }

    .secondary,
    .attribution {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .attribution {
      margin: 0;
      padding: var(--gp-space-2) var(--gp-space-3);
      border-top: 1px solid var(--gp-color-outline);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AddressField {
  private readonly geocoding = inject(GeocodingService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly translate = inject(TranslateService);

  readonly label = input.required<string>();
  readonly required = input(false);
  /** Übersetzte Fehlermeldung des Formulars. */
  readonly error = input<string | null>(null);
  /** Freigegebener Standort: Vorschläge nach Nähe sortiert (wird auf etwa 1 km gerundet). */
  readonly near = input<GeoLocation | null>(null);
  /** Text im Feld (Straße und Hausnummer oder die freie Eingabe). */
  readonly value = model('');
  /** Ein Vorschlag wurde übernommen; das Formular füllt daraus Postleitzahl, Ort, Land und Koordinaten. */
  readonly picked = output<GeoAddress>();

  protected readonly listId = `gp-address-list-${nextId}`;
  private readonly optionPrefix = `gp-address-option-${nextId++}`;

  protected readonly suggestions = signal<readonly GeoAddress[]>([]);
  protected readonly active = signal(-1);
  private readonly expanded = signal(false);
  private pausedUntil = 0;

  protected readonly open = computed(() => this.expanded() && this.suggestions().length > 0);
  protected readonly activeId = computed(() =>
    this.open() && this.active() >= 0 ? this.optionId(this.active()) : null,
  );
  protected readonly hint = computed(() =>
    this.connectivity.offline()
      ? this.translate.instant('gyms.address.offline')
      : this.translate.instant('gyms.address.hint'),
  );
  protected readonly announcement = computed(() => {
    const count = this.suggestions().length;
    if (!this.open()) return '';
    return count === 1
      ? this.translate.instant('gyms.address.countOne')
      : this.translate.instant('gyms.address.count', { count });
  });

  private readonly queries = new Subject<string>();

  constructor() {
    this.queries
      .pipe(
        debounceTime(SUGGEST_DEBOUNCE_MS),
        // Neue Eingabe bricht die überholte Anfrage ab
        switchMap((query) => {
          if (!this.shouldAsk(query)) return of<readonly GeoAddress[]>([]);
          return this.geocoding.suggest(query, this.near()).pipe(
            catchError(() => {
              // Still auf die Eingabe von Hand wechseln und kurz nicht mehr fragen
              this.pausedUntil = Date.now() + SUGGEST_PAUSE_MS;
              return of<readonly GeoAddress[]>([]);
            }),
          );
        }),
        takeUntilDestroyed(inject(DestroyRef)),
      )
      .subscribe((suggestions) => {
        // Eine Antwort, die während der Entprellung eintrifft, gehört womöglich zu einem längeren, inzwischen
        // gekürzten Text: unter drei Zeichen keine Vorschläge zeigen
        if (this.value().trim().length < MIN_SUGGEST_LENGTH) suggestions = [];
        this.suggestions.set(suggestions);
        this.active.set(-1);
      });
  }

  protected typed(text: string): void {
    this.value.set(text);
    this.expanded.set(true);
    if (text.trim().length < MIN_SUGGEST_LENGTH) this.suggestions.set([]);
    this.queries.next(text.trim());
  }

  protected key(event: KeyboardEvent): void {
    const count = this.suggestions().length;
    switch (event.key) {
      case 'ArrowDown':
        if (!count) return;
        event.preventDefault();
        this.expanded.set(true);
        this.active.set((this.active() + 1) % count);
        break;
      case 'ArrowUp':
        if (!count) return;
        event.preventDefault();
        this.expanded.set(true);
        this.active.set(this.active() <= 0 ? count - 1 : this.active() - 1);
        break;
      case 'Enter':
        if (this.open() && this.active() >= 0) {
          event.preventDefault();
          this.pick(this.suggestions()[this.active()]);
        }
        break;
      case 'Escape':
        if (this.open()) {
          event.preventDefault();
          this.close();
        }
        break;
    }
  }

  protected pick(suggestion: GeoAddress): void {
    const street = suggestion.street
      ? [suggestion.street, suggestion.houseNumber].filter(Boolean).join(' ')
      : null;
    this.value.set(street ?? this.value());
    this.picked.emit(suggestion);
    this.close();
    this.suggestions.set([]);
  }

  protected close(): void {
    this.expanded.set(false);
    this.active.set(-1);
  }

  protected optionId(index: number): string {
    return `${this.optionPrefix}-${index}`;
  }

  /** Erste Zeile: Name oder Straße mit Hausnummer, sonst Ort. */
  protected primary(suggestion: GeoAddress): string {
    const street = [suggestion.street, suggestion.houseNumber].filter(Boolean).join(' ');
    return suggestion.name ?? (street || suggestion.city || suggestion.label);
  }

  /** Zweite Zeile: der Rest der Adresse. */
  protected secondary(suggestion: GeoAddress): string | null {
    const street = [suggestion.street, suggestion.houseNumber].filter(Boolean).join(' ');
    const place = [suggestion.postalCode, suggestion.city].filter(Boolean).join(' ');
    const parts = suggestion.name ? [street, place] : street ? [place] : [];
    const rest = parts.filter(Boolean).join(', ');
    return rest || null;
  }

  private shouldAsk(query: string): boolean {
    return (
      query.length >= MIN_SUGGEST_LENGTH &&
      this.connectivity.online() &&
      Date.now() >= this.pausedUntil
    );
  }
}
