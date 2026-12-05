import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { Gym } from '../../core/gyms/gym';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { GymStore } from '../../core/gyms/gym.service';
import { type GymContribution, GymContributionApi } from '../../core/gyms/gym-contribution';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Switch } from '../../shared/ui/form/switch';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { List } from '../../shared/ui/list/list';

/**
 * Einstellungen → „Mein Gym“ (#82, FA-GYM-17): festes Gym bzw. Anbieter mit „Wechseln“ und „Entfernen“, Favoriten
 * mit „Entfernen“, Schalter „Gym automatisch erkennen“ (#86, nur dieses Gerät). Geht offline; festes Gym und Favoriten
 * laufen über die Warteschlange auf alle Geräte. „Meine Mitwirkung“ (#90, FA-GYM-20): bestätigte und gepflegte Geräte,
 * nur online und nur für die Person selbst.
 */
@Component({
  selector: 'gp-my-gym',
  imports: [Button, Card, List, RouterLink, Switch, TranslatePipe],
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
    <section class="group" aria-labelledby="my-gym-contribution">
      <h2 id="my-gym-contribution" class="label">
        {{ 'gyms.mine.contributionTitle' | translate }}
      </h2>
      <gp-card class="card" data-testid="my-gym-contribution">
        @if (contribution(); as value) {
          <p class="value">
            {{ 'gyms.mine.contribution' | translate: value }}
          </p>
          <p class="hint">{{ 'gyms.mine.contributionHint' | translate }}</p>
        } @else if (offline()) {
          <p class="hint">{{ 'gyms.mine.contributionOffline' | translate }}</p>
        } @else if (contributionFailed()) {
          <p class="hint">{{ 'gyms.mine.contributionFailed' | translate }}</p>
        } @else {
          <p class="hint">{{ 'gyms.mine.contributionLoading' | translate }}</p>
        }
      </gp-card>
    </section>

    <section class="group" aria-labelledby="my-gym-detect">
      <h2 id="my-gym-detect" class="label">{{ 'gym.detect.title' | translate }}</h2>
      <gp-card class="card">
        <!-- Zustimmung je Gerät (#86, FA-GYM-21, NFA-12): vor der Browserfrage ein Erklärtext -->
        <!-- Nach „Abbrechen“ neu aufgebaut, damit der Schalter wieder aus steht -->
        @for (revision of [revision()]; track revision) {
          <gp-switch
            data-testid="gym-detect"
            [label]="'gym.detect.switch' | translate"
            [hint]="'gym.detect.hint' | translate"
            [value]="current.consent()"
            (valueChange)="toggle($event)"
          />
        }
        @if (current.consent() && current.blocked()) {
          <p class="hint" role="status" data-testid="gym-detect-blocked">
            {{ 'gym.detect.blocked' | translate }}
          </p>
        }
      </gp-card>
    </section>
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
  protected readonly current = inject(CurrentGymService);
  private readonly confirm = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly contributions = inject(GymContributionApi);
  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly revision = signal(0);
  protected readonly contribution = signal<GymContribution | null>(null);
  protected readonly contributionFailed = signal(false);

  constructor() {
    // Laden, sobald online (auch nach dem Wiederverbinden), bis ein Stand da ist
    effect(() => {
      if (this.offline()) return;
      untracked(() => {
        if (this.contribution() === null) void this.loadContribution();
      });
    });
  }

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

  /**
   * Einschalten erst nach dem Erklärtext (vor der Browserfrage); Ausschalten sofort, danach keine Ortung mehr. Lehnt
   * die Person ab, bleibt der Schalter aus.
   */
  protected async toggle(on: boolean): Promise<void> {
    if (!on) {
      await this.current.setConsent(false);
      return;
    }
    const agreed = await this.confirm.confirm({
      title: this.text('gym.detect.confirmTitle'),
      message: this.text('gym.detect.confirmText'),
      confirmLabel: this.text('gym.detect.confirm'),
      cancelLabel: this.text('gym.detect.cancel'),
    });
    if (agreed) await this.current.setConsent(true);
    else this.revision.update((value) => value + 1);
  }

  private async loadContribution(): Promise<void> {
    try {
      this.contribution.set(await this.contributions.load());
      this.contributionFailed.set(false);
    } catch {
      this.contributionFailed.set(true);
    }
  }

  private text(key: string): string {
    return this.translate.instant(key) as string;
  }

  protected clear(): Promise<void> {
    return this.store.homeGymId() ? this.store.setHomeGym(null) : this.store.setProvider(null);
  }
}
