import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../core/auth/account.service';
import { Icon } from '../shared/icon/icon';
import { IconName } from '../shared/icon/icon-names';
import { Logo } from '../shared/logo/logo';
import { AiButton } from './ai-button';
import { ShellStateService } from './shell-state.service';

/** Navigationsform je Stufe (docs/04 §3): Bottom-Navigation, Schiene ab L, Seitenleiste ab XL. */
export type NavMode = 'bar' | 'rail' | 'sidebar';

interface NavItem {
  readonly path: string;
  readonly label: string;
  readonly icon: IconName;
}

const HOME: NavItem = { path: '/', label: 'nav.home', icon: 'home' };
const PLANS: NavItem = { path: '/plans', label: 'nav.plans', icon: 'plans' };
const STATISTICS: NavItem = { path: '/statistics', label: 'nav.statistics', icon: 'statistics' };
const RIVALS: NavItem = { path: '/rivals', label: 'nav.rivals', icon: 'rivals' };
const NUTRITION: NavItem = { path: '/nutrition', label: 'nav.nutrition', icon: 'nutrition' };
const SETTINGS: NavItem = { path: '/settings', label: 'nav.settings', icon: 'settings' };

/**
 * Hauptnavigation in drei Formen. Kontrahenten erscheinen in Schiene und Seitenleiste nur bei
 * eingeschaltetem Modus (docs/04 §4.1); in der Bottom-Navigation zeigt dann das Home-Symbol einen
 * Punkt für ungelesene Mitteilungen. Statistik steht nur in der Seitenleiste (Klärung #23 Punkt 6).
 */
@Component({
  selector: 'gp-main-nav',
  imports: [AiButton, Icon, Logo, RouterLink, RouterLinkActive, TranslatePipe],
  templateUrl: './main-nav.html',
  styleUrl: './main-nav.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': "'mode-' + mode()" },
})
export class MainNav {
  readonly mode = input.required<NavMode>();
  readonly aiActive = input(false);
  /** Langes Drücken der KI-Schaltfläche (Spracheingabe, #114). */
  readonly aiLongPress = output<void>();

  protected readonly state = inject(ShellStateService);
  protected readonly account = inject(AccountService);

  protected readonly items = computed<readonly NavItem[]>(() => {
    const rivals = this.state.rivalsEnabled() ? [RIVALS] : [];
    switch (this.mode()) {
      case 'bar':
        return [HOME, PLANS, NUTRITION, SETTINGS];
      case 'rail':
        return [HOME, PLANS, ...rivals, NUTRITION, SETTINGS];
      case 'sidebar':
        return [HOME, PLANS, STATISTICS, ...rivals, NUTRITION, SETTINGS];
    }
  });

  /** Punkt bzw. Zähler für ungelesene Mitteilungen der Kontrahenten. */
  protected readonly unread = computed(() =>
    this.state.rivalsEnabled() ? this.state.rivalsUnread() : 0,
  );
}
