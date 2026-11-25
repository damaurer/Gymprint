import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Seite der Administration (#44): Überschrift und Beschreibung, Inhalt (meist Tabelle) und ab Stufe XL
 * rechts daneben der Detailbereich (`[gpAdminDetail]`), darunter unter dem Inhalt. Aktionen der Seite
 * stehen in `[gpAdminActions]` neben der Überschrift.
 */
@Component({
  selector: 'gp-admin-page',
  template: `
    <header class="head">
      <div>
        <h2 class="title">{{ title() }}</h2>
        @if (description()) {
          <p class="description">{{ description() }}</p>
        }
      </div>
      <div class="actions"><ng-content select="[gpAdminActions]" /></div>
    </header>
    <div class="main"><ng-content /></div>
    @if (detailLabel()) {
      <aside class="detail" [attr.aria-label]="detailLabel()">
        <ng-content select="[gpAdminDetail]" />
      </aside>
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: end;
      justify-content: space-between;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .description {
      max-width: 60ch;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .main {
      display: grid;
      gap: var(--gp-space-4);
      min-width: 0;
    }

    @include bp.from(bp.$xlarge) {
      :host(.with-detail) {
        grid-template-columns: minmax(0, 1fr) 320px;
        align-items: start;
      }

      .head {
        grid-column: 1 / -1;
      }

      .detail {
        position: sticky;
        top: var(--gp-space-4);
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.with-detail]': '!!detailLabel()' },
})
export class AdminPage {
  readonly title = input.required<string>();
  readonly description = input<string>();
  /** Übersetzter Name des Detailbereichs für Screenreader; ohne Angabe gibt es keinen Detailbereich. */
  readonly detailLabel = input<string>();
}
