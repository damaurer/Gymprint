import { ChangeDetectionStrategy, Component, input, signal } from '@angular/core';
import { RouterOutlet } from '@angular/router';

/**
 * Muster „Liste und Detail“ (docs/04 §4.2): ab Stufe L nebeneinander (ein Drittel zu zwei Dritteln),
 * darunter entweder Liste oder Detail. Das Detail hat eine eigene Kindroute (z. B. /history/:id),
 * damit Links, Neuladen und die Zurück-Geste wie bei einem eigenen Bildschirm funktionieren.
 * Inhalt ohne Attribut ist die Liste, `[gpDetailEmpty]` erscheint ab L, solange kein Detail offen ist.
 */
@Component({
  selector: 'gp-list-detail',
  imports: [RouterOutlet],
  template: `
    <section class="list" [attr.aria-label]="listLabel()">
      <ng-content />
    </section>
    <section class="detail" [attr.aria-label]="detailLabel()">
      <router-outlet (activate)="detailOpen.set(true)" (deactivate)="detailOpen.set(false)" />
      @if (!detailOpen()) {
        <div class="empty"><ng-content select="[gpDetailEmpty]" /></div>
      }
    </section>
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-6);
    }

    :host(.detail-open) .list,
    :host(:not(.detail-open)) .detail {
      display: none;
    }

    @include bp.from(bp.$large) {
      :host {
        grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
        align-items: start;
      }

      :host(.detail-open) .list,
      :host(:not(.detail-open)) .detail {
        display: block;
      }

      /* Längere Details (z. B. Formulare) scrollen für sich; sonst bliebe ihr Ende neben einer langen Liste unerreichbar */
      .detail {
        position: sticky;
        top: var(--gp-space-4);
        max-height: calc(100dvh - 2 * var(--gp-space-4));
        overflow-y: auto;
        overscroll-behavior: contain;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.detail-open]': 'detailOpen()' },
})
export class ListDetail {
  /** Übersetzte Namen der beiden Bereiche für Screenreader. */
  readonly listLabel = input.required<string>();
  readonly detailLabel = input.required<string>();
  protected readonly detailOpen = signal(false);
}
