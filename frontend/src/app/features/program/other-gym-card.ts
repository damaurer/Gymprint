import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { GymStore } from '../../core/gyms/gym.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { SyncService } from '../../core/offline/sync.service';
import { ProgramService } from '../../core/program/program.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

/** „Nicht jetzt“ gilt für dieses Gym 30 Tage auf diesem Gerät. */
const DISMISS_KEY = 'program.otherGymDismissed';
const DISMISS_TTL_MS = 30 * 24 * 60 * 60_000;

/**
 * Karte auf dem Dashboard (FA-GYM-29, #109): Trainiert die Person regelmäßig in einem anderen Gym als dem des
 * Programms (drei der letzten vier Einheiten, `regularOtherGym`), bietet sie an, das feste Gym zu wechseln und einen
 * Vorschlag für dieses Gym zu erstellen. „Nicht jetzt“ blendet sie für dieses Gym aus.
 */
@Component({
  selector: 'gp-other-gym-card',
  imports: [Button, Card, OnlineOnly, TranslatePipe],
  template: `
    @if (gymId() && name(); as name) {
      <gp-card class="other-gym" data-testid="other-gym-card">
        <h3 class="label">{{ 'programProposal.otherGym.title' | translate }}</h3>
        <p class="meta">{{ 'programProposal.otherGym.text' | translate: { gym: name } }}</p>
        <div class="actions">
          <button
            gpButton="primary"
            type="button"
            gpOnlineOnly
            data-testid="other-gym-switch"
            [attr.aria-disabled]="busy() ? 'true' : null"
            (click)="switchGym()"
          >
            {{ 'programProposal.otherGym.switch' | translate }}
          </button>
          <button gpButton="text" type="button" data-testid="other-gym-dismiss" (click)="dismiss()">
            {{ 'programProposal.otherGym.dismiss' | translate }}
          </button>
        </div>
      </gp-card>
    }
  `,
  styles: `
    .other-gym {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label,
    .meta {
      margin: 0;
    }

    .meta {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OtherGymCard {
  private readonly programs = inject(ProgramService);
  private readonly gyms = inject(GymStore);
  private readonly currentGym = inject(CurrentGymService);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly busy = signal(false);
  private readonly dismissed = signal<string | null>(null);

  protected readonly gymId = computed(() => {
    const id = this.programs.regularOtherGym();
    if (!id || id === this.dismissed() || this.programs.proposal()?.status === 'generating')
      return null;
    return id;
  });
  protected readonly name = computed(() => {
    const id = this.gymId();
    return id ? (this.currentGym.known(id)?.name ?? null) : null;
  });

  constructor() {
    void this.store
      .cached<string>(DISMISS_KEY)
      .then((id) => {
        if (id) this.dismissed.set(id);
      })
      .catch(() => undefined);
  }

  /** Festes Gym wechseln, abgleichen (damit der Server den Wechsel kennt) und einen Vorschlag für dieses Gym anfordern. */
  protected async switchGym(): Promise<void> {
    const id = this.gymId();
    if (!id || this.busy()) return;
    this.busy.set(true);
    try {
      await this.gyms.setHomeGym(id);
      await this.sync.sync();
      const result = await this.programs.requestProposal({ gymId: id, source: 'manual' });
      if ('error' in result) {
        this.toasts.show(this.t(`programProposal.error.${result.error}`));
        return;
      }
      this.toasts.show(this.t('programProposal.otherGym.done'));
    } finally {
      this.busy.set(false);
    }
  }

  protected dismiss(): void {
    const id = this.gymId();
    if (!id) return;
    this.dismissed.set(id);
    void this.store.cache(DISMISS_KEY, id, DISMISS_TTL_MS).catch(() => undefined);
  }

  private t(key: string): string {
    return this.translate.instant(key) as string;
  }
}
