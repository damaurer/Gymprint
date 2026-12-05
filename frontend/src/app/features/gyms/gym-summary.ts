import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { type Gym, isHomegym, isSharedWithMe } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { GymBadge } from './gym-badge';

/**
 * Eine Zeile der Gym-Suche (`GymSuche`, docs/04 §5.18): Name als Link, darunter Anbieter (sonst „unabhängig“) und
 * Entfernung (nur mit Standort), dazu die Kennzeichen „festes Gym“, „Favorit“, „gesperrt“ und „wird übertragen“.
 */
@Component({
  selector: 'gp-gym-summary',
  imports: [GymBadge, RouterLink, TranslatePipe],
  template: `
    <div class="text">
      <a class="name" [routerLink]="['/gyms', gym().id]">{{ gym().name }}</a>
      <span class="sub">{{ sub() }}</span>
    </div>
    <div class="badges">
      @if (store.isHome(gym())) {
        <gp-gym-badge kind="home">{{ 'gyms.badge.home' | translate }}</gp-gym-badge>
      } @else if (store.isProvider(gym())) {
        <gp-gym-badge kind="provider">{{ 'gyms.badge.provider' | translate }}</gp-gym-badge>
      }
      @if (store.isFavorite(gym())) {
        <gp-gym-badge kind="favorite">{{ 'gyms.badge.favorite' | translate }}</gp-gym-badge>
      }
      @if (gym().status === 'blocked') {
        <gp-gym-badge kind="blocked">{{ 'gyms.badge.blocked' | translate }}</gp-gym-badge>
      }
      @if (local(); as state) {
        <gp-gym-badge [kind]="state.kind === 'sending' ? 'local' : 'warning'">
          {{ 'gyms.badge.' + state.kind | translate }}
        </gp-gym-badge>
      }
    </div>
  `,
  styles: `
    :host {
      display: flex;
      flex: 1;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2) var(--gp-space-3);
      min-width: 0;
    }

    .text {
      display: grid;
      flex: 1;
      min-width: 12rem;
    }

    .name {
      color: var(--gp-color-text-strong);
      font: var(--gp-text-title-m);
      text-decoration: none;
      overflow-wrap: anywhere;
    }

    .name:hover {
      text-decoration: underline;
    }

    /* Ganze Zeile antippbar, der Link bleibt das eine Fokusziel */
    .name::after {
      content: '';
      position: absolute;
      inset: 0;
    }

    .sub {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .badges {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymSummary {
  protected readonly store = inject(GymStore);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  readonly gym = input.required<Gym>();
  readonly distanceMeters = input<number | null>(null);

  protected readonly local = computed(() => this.store.localStates().get(this.gym().id) ?? null);

  protected readonly sub = computed(() => {
    const gym = this.gym();
    // Homegyms (#89): ohne Anbieter und Ort
    if (isHomegym(gym))
      return this.translate.instant(
        isSharedWithMe(gym) ? 'gyms.home.sharedWithYou' : 'gyms.home.label',
      ) as string;
    const parts = [
      gym.providerName ?? (this.translate.instant('gyms.independent') as string),
      gym.city,
    ];
    const distance = this.distanceMeters();
    if (distance !== null) parts.push(this.format.distance(distance));
    return parts.filter(Boolean).join(' · ');
  });
}
