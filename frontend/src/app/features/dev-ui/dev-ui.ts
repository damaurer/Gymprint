import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { Avatar } from '../../shared/ui/avatar/avatar';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Metric, Metrics } from '../../shared/ui/card/metrics';
import { Chip } from '../../shared/ui/chip/chip';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { List } from '../../shared/ui/list/list';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';

/**
 * Lebende Referenz der Basisbausteine (#34), nur in der Entwicklung (`pnpm start`, isDevMode).
 * Jeder Baustein erscheint nebeneinander im dunklen und hellen Design.
 */
@Component({
  selector: 'gp-dev-ui',
  imports: [
    Avatar,
    Button,
    Card,
    Chip,
    EmptyState,
    Icon,
    List,
    Metric,
    Metrics,
    NumberInput,
    Skeleton,
    TranslatePipe,
  ],
  templateUrl: './dev-ui.html',
  styleUrl: './dev-ui.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DevUi {
  protected readonly themes = ['dark', 'light'] as const;
  protected readonly weight = signal(62.5);
  protected readonly reps = signal(9);
  protected readonly selectedChip = signal('push');

  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected showToast(withAction: boolean): void {
    const t = (key: string) => this.translate.instant(`devUi.sample.${key}`);
    if (withAction) {
      this.toasts.show(t('toastDeleted'), {
        actionLabel: t('undo'),
        action: () => this.toasts.show(t('toastRestored')),
      });
    } else {
      this.toasts.show(t('toastSaved'));
    }
  }
}
