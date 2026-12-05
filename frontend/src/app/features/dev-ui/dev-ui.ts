import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Field, Input } from '../../shared/ui/form/field';
import { Segmented } from '../../shared/ui/form/segmented';
import { Switch } from '../../shared/ui/form/switch';
import { TabPanel, Tabs } from '../../shared/ui/form/tabs';
import { IsoWeekday, Weekdays } from '../../shared/ui/form/weekdays';
import { Menu, MenuItem, MenuTrigger } from '../../shared/ui/menu/menu';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Tooltip } from '../../shared/ui/tooltip/tooltip';
import { DevCharts } from './dev-charts';
import { DevNutritionEntry, DevPlanMenu } from './dev-sheets';
import { AiButton } from '../../layout/ai-button';
import { StatusBar } from '../../layout/status-bar';
import { Avatar } from '../../shared/ui/avatar/avatar';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Metric, Metrics } from '../../shared/ui/card/metrics';
import { Chip } from '../../shared/ui/chip/chip';
import { DataTable } from '../../shared/ui/data-table/data-table';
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
    ActionBar,
    AiButton,
    DevCharts,
    StatusBar,
    Field,
    Input,
    Menu,
    MenuItem,
    MenuTrigger,
    Segmented,
    Switch,
    TabPanel,
    Tabs,
    Tooltip,
    Weekdays,
    Avatar,
    Button,
    Card,
    Chip,
    DataTable,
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

  /** Beispielnamen (Eigennamen, keine Übersetzung) */
  protected readonly people = ['Mia Berger', 'Sam Okafor', 'Ben Otto'];
  protected readonly aiStates = ['ready', 'working', 'action', 'error'] as const;
  /** Tabelle ab Stufe M, darunter Karten (ADR 0019) */
  protected readonly tableRows = [
    { name: 'Kniebeuge', sets: 5 },
    { name: 'Bankdrücken', sets: 4 },
  ];
  protected readonly tableKey = (row: { name: string }) => row.name;
  protected readonly reminders = signal(true);
  protected readonly unit = signal<string | null>('kg');
  protected readonly days = signal<readonly IsoWeekday[]>([1, 3, 5]);
  protected readonly tab = signal('week');
  protected readonly name = signal('');

  private readonly toasts = inject(ToastService);
  private readonly sheets = inject(SheetService);
  private readonly confirms = inject(ConfirmService);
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

  protected toastsShow(key: string): void {
    this.toasts.show(this.t(key));
  }

  protected t(key: string): string {
    return this.translate.instant(`devUi.sample.${key}`);
  }

  protected async openPlanMenu(): Promise<void> {
    const plan = this.t('planName');
    const choice = await this.sheets.open<string>(DevPlanMenu, { label: plan, data: plan }).result;
    if (choice) this.toasts.show(this.t(choice));
  }

  protected async openNutrition(): Promise<void> {
    const food = await this.sheets.open<string>(DevNutritionEntry, {
      label: this.t('nutritionTitle'),
    }).result;
    if (food) this.toasts.show(this.t('toastSaved'));
  }

  protected async confirmFinish(): Promise<void> {
    const confirmed = await this.confirms.confirm({
      title: this.t('finishTitle'),
      message: this.t('finishMessage'),
      confirmLabel: this.t('finishConfirm'),
    });
    this.toasts.show(this.t(confirmed ? 'toastSaved' : 'cancelled'));
  }

  protected async confirmDeleteAccount(): Promise<void> {
    const confirmed = await this.confirms.confirm({
      title: this.t('deleteAccountTitle'),
      message: this.t('deleteAccountMessage'),
      confirmLabel: this.t('deleteAccountConfirm'),
      danger: true,
      requireText: this.t('deleteWord'),
    });
    this.toasts.show(this.t(confirmed ? 'deleted' : 'cancelled'));
  }
}
