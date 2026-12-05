import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { GymStore } from '../../core/gyms/gym.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { Icon } from '../../shared/icon/icon';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';

/**
 * Gruppe „Gym“ der Einstellungen (#82): Zeile „Mein Gym“ mit festem Gym bzw. Anbieter und Anzahl der Favoriten, dazu
 * „Gym-Fragen nach dem Training“ (#87, FA-GYM-11; Einstellung dieses Geräts).
 */
@Component({
  selector: 'gp-gym-settings',
  imports: [Card, Icon, RouterLink, Switch, TranslatePipe],
  template: `
    <gp-card>
      <a class="row" routerLink="/settings/gym" data-testid="settings-gym">
        <span class="text">
          <span class="label">{{ 'settings.gym.mine' | translate }}</span>
          <span class="hint">{{ summary() }}</span>
        </span>
        <gp-icon name="chevron-right" />
      </a>
      <gp-switch
        data-testid="settings-gym-questions"
        [label]="'settings.gym.questions' | translate"
        [hint]="'settings.gym.questionsHint' | translate"
        [value]="device.gymQuestions()"
        (valueChange)="device.gymQuestions.set($event)"
      />
    </gp-card>
  `,
  styles: `
    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    gp-icon {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymSettings {
  private readonly store = inject(GymStore);
  private readonly translate = inject(TranslateService);
  protected readonly device = inject(DeviceSettingsService);

  protected readonly summary = computed(() => {
    const home = this.store.homeGymId();
    const provider = this.store.providerId();
    const favorites = this.store.favorites().length;
    const parts: string[] = [];
    if (home) parts.push(this.store.mirrored(home)?.name ?? this.text('settings.gym.home'));
    else if (provider)
      parts.push(
        this.store.gyms().find((gym) => gym.providerId === provider)?.providerName ??
          this.text('settings.gym.provider'),
      );
    else parts.push(this.text('settings.gym.none'));
    if (favorites > 0) parts.push(this.text('settings.gym.favorites', { count: favorites }));
    return parts.join(' · ');
  });

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
