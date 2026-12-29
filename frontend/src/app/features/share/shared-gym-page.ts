import { HttpErrorResponse } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { GYM_SHARE_ROUTE, type HomegymPreview } from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { Logo } from '../../shared/logo/logo';
import { Button } from '../../shared/ui/button/button';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

type ViewState =
  'loading' | 'signedOut' | 'offline' | 'unavailable' | 'failed' | 'preview' | 'joining';

/**
 * Bildschirm `GeteiltesHomegym` (#89, FA-GYM-18a) unter `/share/gym/:token`, ohne Rahmen. Nur online und angemeldet:
 * ohne Anmeldung „Anmelden, um mitzunutzen“ mit Rückkehr auf denselben Link; angemeldet die Vorschau mit Name und
 * Geräten nach Bereichen, unten fest „Mitnutzen“. Wer geteilt hat, steht nirgends. Ungültige, abgelaufene und
 * widerrufene Links zeigen dieselbe neutrale Meldung. Wer schon mitnutzt (oder das eigene Homegym öffnet), kommt
 * direkt zum Gym.
 */
@Component({
  selector: 'gp-shared-gym-page',
  imports: [Button, Logo, OnlineOnly, RouterLink, TranslatePipe],
  template: `
    <main class="page">
      <gp-logo class="logo" />
      <article
        class="card"
        aria-labelledby="shared-gym-title"
        [attr.aria-busy]="state() === 'loading'"
      >
        <p class="eyebrow">{{ 'gyms.shared.eyebrow' | translate }}</p>
        @switch (state()) {
          @case ('loading') {
            <h1 id="shared-gym-title" class="title">{{ 'gyms.shared.loading' | translate }}</h1>
          }
          @case ('signedOut') {
            <h1 id="shared-gym-title" class="title">
              {{ 'gyms.shared.signedOutTitle' | translate }}
            </h1>
            <p class="text">{{ 'gyms.shared.signedOutText' | translate }}</p>
            <button gpButton type="button" data-testid="shared-gym-login" (click)="login()">
              {{ 'gyms.shared.login' | translate }}
            </button>
          }
          @case ('offline') {
            <h1 id="shared-gym-title" class="title">
              {{ 'gyms.shared.offlineTitle' | translate }}
            </h1>
            <p class="text">{{ 'gyms.shared.offlineText' | translate }}</p>
            <button gpButton="secondary" type="button" (click)="load()">
              {{ 'gyms.shared.retry' | translate }}
            </button>
          }
          @case ('unavailable') {
            <h1 id="shared-gym-title" class="title" data-testid="shared-gym-unavailable">
              {{ 'gyms.shared.unavailableTitle' | translate }}
            </h1>
            <p class="text">{{ 'gyms.shared.unavailableText' | translate }}</p>
            <a gpButton="secondary" routerLink="/gyms">{{ 'gyms.shared.toGyms' | translate }}</a>
          }
          @case ('failed') {
            <h1 id="shared-gym-title" class="title">{{ 'gyms.shared.failedTitle' | translate }}</h1>
            <p class="text">{{ 'error.internal' | translate }}</p>
            <button gpButton="secondary" type="button" (click)="load()">
              {{ 'gyms.shared.retry' | translate }}
            </button>
          }
          @default {
            @if (preview(); as gym) {
              <h1 id="shared-gym-title" class="title" data-testid="shared-gym-name">
                {{ gym.name }}
              </h1>
              <p class="meta">{{ meta() }}</p>
              <p class="text">
                {{ 'gyms.shared.permission.' + gym.permission | translate }}
              </p>
              @for (area of gym.equipment.areas; track area.area ?? '') {
                <section class="area" [attr.aria-label]="areaName(area.area)">
                  <h2 class="subtitle">{{ areaName(area.area) }} · {{ area.items.length }}</h2>
                  <ul class="items" role="list">
                    @for (item of area.items; track item.id) {
                      <li class="item" data-testid="shared-gym-item">
                        {{ item.name }}
                        @if (item.quantity > 1) {
                          <span class="meta">× {{ item.quantity }}</span>
                        }
                      </li>
                    }
                  </ul>
                </section>
              } @empty {
                <p class="meta">{{ 'gyms.shared.noEquipment' | translate }}</p>
              }
              <div class="bar">
                <button
                  gpButton
                  type="button"
                  gpOnlineOnly
                  data-testid="shared-gym-join"
                  [disabled]="state() === 'joining'"
                  (click)="join()"
                >
                  {{ 'gyms.shared.join' | translate }}
                </button>
              </div>
            }
          }
        }
      </article>
    </main>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .page {
      display: grid;
      align-content: start;
      gap: var(--gp-space-4);
      max-width: 40rem;
      min-height: 100dvh;
      margin: 0 auto;
      padding: var(--gp-page-margin);
      padding-top: calc(var(--gp-page-margin) + env(safe-area-inset-top));
      padding-bottom: calc(var(--gp-touch-min) + var(--gp-space-8) + env(safe-area-inset-bottom));
    }

    .logo {
      --gp-logo-size: 40px;

      color: var(--gp-color-action);
    }

    .card {
      display: grid;
      gap: var(--gp-space-3);
    }

    @include bp.from(bp.$medium) {
      .page {
        align-content: center;
        padding-bottom: var(--gp-page-margin);
      }

      .card {
        padding: var(--gp-space-6);
        border: 1px solid var(--gp-color-outline);
        border-radius: var(--gp-radius-l);
        background: var(--gp-color-surface);
      }
    }

    .eyebrow,
    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .eyebrow {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .subtitle {
      font: var(--gp-text-title-m);
      overflow-wrap: anywhere;
    }

    .text {
      font: var(--gp-text-body);
    }

    .area {
      display: grid;
      gap: var(--gp-space-2);
    }

    .items {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
      padding: var(--gp-space-2) var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface-alt);
      overflow-wrap: anywhere;
    }

    .bar {
      position: fixed;
      inset-inline: 0;
      bottom: 0;
      display: grid;
      padding: var(--gp-space-3) var(--gp-page-margin)
        calc(var(--gp-space-3) + env(safe-area-inset-bottom));
      background: var(--gp-color-surface);
      border-top: 1px solid var(--gp-color-outline);
    }

    @include bp.from(bp.$medium) {
      .bar {
        position: static;
        padding: 0;
        background: none;
        border-top: 0;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SharedGymPage implements OnInit {
  readonly token = input.required<string>();

  private readonly homegyms = inject(HomegymShareService);
  private readonly account = inject(AccountService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly translate = inject(TranslateService);
  private readonly toasts = inject(ToastService);
  private readonly router = inject(Router);

  protected readonly state = signal<ViewState>('loading');
  protected readonly preview = signal<HomegymPreview | null>(null);

  protected readonly meta = computed(() => {
    const gym = this.preview();
    if (!gym) return '';
    const count = gym.equipment.areas.reduce((sum, area) => sum + area.items.length, 0);
    return this.text('gyms.shared.equipmentCount', { count });
  });

  ngOnInit(): void {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.state.set('loading');
    let signedIn: boolean;
    try {
      signedIn = (await this.account.ensureLoaded()) !== null;
    } catch {
      this.state.set('offline');
      return;
    }
    if (!signedIn) {
      this.state.set('signedOut');
      return;
    }
    if (this.connectivity.offline()) {
      this.state.set('offline');
      return;
    }
    try {
      const preview = await this.homegyms.preview(this.token());
      // Schon dabei: direkt zum Gym, außer ein Link mit „Mitpflegen“ hebt eine „Nur ansehen“ an
      if (
        preview.access === 'owner' ||
        preview.access === 'edit' ||
        (preview.access === 'view' && preview.permission === 'view')
      ) {
        await this.router.navigate(['/gyms', preview.gymId], { replaceUrl: true });
        return;
      }
      this.preview.set(preview);
      this.state.set('preview');
    } catch (error) {
      this.state.set(this.failure(error));
    }
  }

  protected areaName(area: string | null): string {
    return area ?? this.text('gyms.equipment.noArea');
  }

  protected login(): void {
    this.account.login(`${GYM_SHARE_ROUTE}/${this.token()}`);
  }

  protected async join(): Promise<void> {
    if (this.state() !== 'preview') return;
    this.state.set('joining');
    try {
      const result = await this.homegyms.join(this.token());
      this.toasts.show(this.text('gyms.shared.joined'));
      await this.router.navigate(['/gyms', result.gymId], { replaceUrl: true });
    } catch (error) {
      const failure = this.failure(error);
      if (failure === 'unavailable') {
        this.state.set('unavailable');
        return;
      }
      this.state.set('preview');
      this.toasts.show(
        this.text(failure === 'offline' ? 'gyms.shared.offlineText' : 'gyms.shared.joinFailed'),
      );
    }
  }

  private failure(error: unknown): ViewState {
    if (error instanceof HttpErrorResponse) {
      if (error.status === 404) return 'unavailable';
      if (error.status === 401) return 'signedOut';
      if (error.status === 0) return 'offline';
    }
    return 'failed';
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
