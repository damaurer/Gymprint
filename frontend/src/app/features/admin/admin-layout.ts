import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AdminOverviewStore } from './admin-overview.store';

/**
 * Rahmen der Administration nach dem Artboard `Admin` (#44, docs/04 §5.20): Bereiche als Reihe mit
 * Zählern offener Punkte, darunter die Seite mit Inhalt und Detailbereich. Das Muster gilt für alle
 * Bereiche ohne eigenes Artboard (Klärung #23 Punkt 7).
 */
@Component({
  selector: 'gp-admin-layout',
  imports: [RouterLink, RouterLinkActive, RouterOutlet, TranslatePipe],
  template: `
    <nav class="areas" [attr.aria-label]="'admin.nav.label' | translate">
      <ul>
        @for (page of store.pages(); track page.path) {
          <li>
            <a
              class="area"
              [routerLink]="page.path"
              routerLinkActive="active"
              ariaCurrentWhenActive="page"
            >
              {{ page.label | translate }}
              @if (page.openItems > 0) {
                <span class="count">
                  · {{ page.openItems }}
                  <span class="gp-sr-only">{{ 'admin.nav.open' | translate }}</span>
                </span>
              }
            </a>
          </li>
        }
      </ul>
    </nav>
    @if (store.failed()) {
      <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
    }
    <router-outlet />
  `,
  styleUrl: './admin-layout.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminLayout {
  protected readonly store = inject(AdminOverviewStore);

  constructor() {
    void this.store.load();
  }
}
