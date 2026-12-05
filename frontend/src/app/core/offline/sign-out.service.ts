import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { AccountService } from '../auth/account.service';
import { PushService } from '../notifications/push.service';
import { LocalStore } from './local-store.service';

export interface SignOutOptions {
  /** Lokale Kopie auf diesem Gerät löschen; geht nur mit leerer Warteschlange. */
  readonly deleteLocalData?: boolean;
}

/**
 * Abmelden aus der Oberfläche (#49): prüft vorher die Warteschlange. Mit nicht übertragenen Änderungen warnt
 * es mit deren Anzahl und löscht nie lokale Daten; die Änderungen gehen nach der nächsten Anmeldung raus.
 * Das eigentliche Abmelden bleibt `AccountService.logout()`.
 */
@Injectable({ providedIn: 'root' })
export class SignOutService {
  private readonly account = inject(AccountService);
  private readonly store = inject(LocalStore);
  private readonly confirmService = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly push = inject(PushService);

  /** `false`, wenn die Person abgebrochen hat. */
  async signOut({ deleteLocalData = false }: SignOutOptions = {}): Promise<boolean> {
    await this.store.settled();
    const count = await this.store.pendingCount();
    if (count > 0) {
      const leave = await this.confirmService.confirm({
        title: this.text('offline.signOut.pendingTitle'),
        message: this.text(
          deleteLocalData ? 'offline.signOut.pendingKeepMessage' : 'offline.signOut.pendingMessage',
          { count },
        ),
        confirmLabel: this.text('offline.signOut.pendingConfirm'),
        danger: true,
      });
      if (!leave) return false;
    } else if (deleteLocalData) {
      const leave = await this.confirmService.confirm({
        title: this.text('offline.signOut.deleteTitle'),
        message: this.text('offline.signOut.deleteMessage'),
        confirmLabel: this.text('offline.signOut.deleteConfirm'),
        danger: true,
      });
      if (!leave) return false;
      // Kam in der Zwischenzeit doch eine Änderung dazu, bleibt alles stehen.
      if (!(await this.store.deleteLocalData())) return this.signOut({ deleteLocalData });
    }
    // Dieses Gerät erhält danach keine Benachrichtigungen dieses Kontos mehr (#91)
    await this.push.beforeSignOut();
    // Nach dem Abmelden öffnet ein Start ohne Verbindung keine Kopie mehr von selbst (geteilte Geräte).
    this.store.forgetLastUsed();
    this.account.logout();
    return true;
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
