import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { PrivacyService } from '../../core/privacy/privacy.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { PrivacyNoticeView } from './privacy-notice-view';

/**
 * Datenschutzhinweise in den Einstellungen (FA-SET-11, #45): jederzeit lesbar, ohne Verbindung aus dem Spiegel auf
 * dem Gerät. Der Seitentitel steht in der Kopfzeile, `#` im Text wird zu h2.
 */
@Component({
  selector: 'gp-privacy-page',
  imports: [PrivacyNoticeView, Skeleton, TranslatePipe],
  template: `
    @if (privacy.notice(); as notice) {
      @if (offline()) {
        <p class="hint" role="status">{{ 'privacy.notice.offline' | translate }}</p>
      }
      <gp-privacy-notice [notice]="notice" headingLevel="2" />
    } @else if (loading()) {
      <gp-skeleton />
    } @else {
      <p class="hint" role="alert">{{ 'privacy.notice.unavailable' | translate }}</p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PrivacyPage {
  protected readonly privacy = inject(PrivacyService);
  protected readonly loading = signal(true);
  /** Angezeigt wird der Spiegel, weil der Server nicht erreichbar war. */
  protected readonly offline = signal(false);

  constructor() {
    void this.load();
  }

  private async load(): Promise<void> {
    try {
      const before = this.privacy.notice();
      const notice = await this.privacy.loadNotice();
      // loadNotice liefert ohne Verbindung den Spiegel zurück, also dasselbe Objekt wie vorher
      this.offline.set(notice !== null && notice === before);
    } catch {
      this.offline.set(this.privacy.notice() !== null);
    } finally {
      this.loading.set(false);
    }
  }
}
