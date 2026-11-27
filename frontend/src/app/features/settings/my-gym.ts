import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import type { Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { List } from '../../shared/ui/list/list';

/**
 * Einstellungen → „Mein Gym“ (#82, FA-GYM-17): festes Gym bzw. Anbieter mit „Wechseln“ und „Entfernen“, Favoriten
 * mit „Entfernen“. Platz für den Schalter „Gym automatisch erkennen“ (#86). Geht offline; Änderungen laufen über die
 * Warteschlange auf alle Geräte.
 */
@Component({
  selector: 'gp-my-gym',
  imports: [Button, Card, List, RouterLink, TranslatePipe],
  template: `
    <section class="group" aria-labelledby="my-gym-home">
      <h2 id="my-gym-home" class="label">{{ 'gyms.mine.homeTitle' | translate }}</h2>
      <gp-card class="card" data-testid="my-gym-home">
        @if (home(); as gym) {
          <p class="value">
            <a [routerLink]="['/gyms', gym.id]">{{ gym.name }}</a>
          </p>
          <p class="hint">{{ 'gyms.mine.homeHint' | translate }}</p>
        } @else if (store.homeGymId()) {
          <p class="value">{{ 'gyms.mine.homeUnknown' | translate }}</p>
        } @else if (provider(); as name) {
          <p class="value">{{ 'gyms.mine.provider' | translate: { provider: name } }}</p>
          <p class="hint">{{ 'gyms.mine.providerHint' | translate }}</p>
        } @else {
          <p class="value">{{ 'gyms.mine.none' | translate }}</p>
          <p class="hint">{{ 'gyms.mine.noneHint' | translate }}</p>
        }
        <div class="actions">
          <a gpButton="secondary" routerLink="/gyms">
            {{ (hasChoice() ? 'gyms.mine.change' : 'gyms.mine.choose') | translate }}
          </a>
          @if (hasChoice()) {
            <button gpButton="text" type="button" (click)="clear()">
              {{ 'gyms.mine.remove' | translate }}
            </button>
          }
        </div>
      </gp-card>
    </section>

    <section class="group" aria-labelledby="my-gym-favorites">
      <h2 id="my-gym-favorites" class="label">{{ 'gyms.mine.favoritesTitle' | translate }}</h2>
      @if (favorites().length > 0) {
        <ul gpList data-testid="my-gym-favorites">
          @for (favorite of favorites(); track favorite.id) {
            <li>
              <span class="text">
                @if (favorite.gym; as gym) {
                  <a [routerLink]="['/gyms', gym.id]">{{ gym.name }}</a>
                } @else {
                  {{ 'gyms.mine.homeUnknown' | translate }}
                }
              </span>
              <button
                gpButton="text"
                type="button"
                [attr.aria-label]="
                  'gyms.mine.removeFavorite'
                    | translate
                      : { name: favorite.gym?.name ?? ('gyms.mine.homeUnknown' | translate) }
                "
                (click)="store.toggleFavorite(favorite.id)"
              >
                {{ 'gyms.mine.remove' | translate }}
              </button>
            </li>
          }
        </ul>
      } @else {
        <p class="hint">{{ 'gyms.mine.noFavorites' | translate }}</p>
      }
    </section>
    <!-- Hier kommt mit #86 der Schalter „Gym automatisch erkennen“ hin. -->
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-6);
      max-width: 40rem;
    }

    .group {
      display: grid;
      gap: var(--gp-space-3);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .card {
      display: grid;
      gap: var(--gp-space-2);
    }

    .value {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .text {
      flex: 1;
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MyGym {
  protected readonly store = inject(GymStore);

  protected readonly home = computed(() => {
    const id = this.store.homeGymId();
    return id ? this.store.mirrored(id) : null;
  });

  protected readonly provider = computed(() => {
    const id = this.store.providerId();
    if (!id) return null;
    return this.store.gyms().find((gym) => gym.providerId === id)?.providerName ?? null;
  });

  protected readonly hasChoice = computed(
    () => this.store.homeGymId() !== null || this.store.providerId() !== null,
  );

  protected readonly favorites = computed<readonly { id: string; gym: Gym | null }[]>(() =>
    this.store.favorites().map((id) => ({ id, gym: this.store.mirrored(id) })),
  );

  protected clear(): Promise<void> {
    return this.store.homeGymId() ? this.store.setHomeGym(null) : this.store.setProvider(null);
  }
}
