import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { SignOutService } from '../../core/offline/sign-out.service';
import { CONSENT_OUTDATED_KEY } from '../../core/privacy/privacy';
import { PrivacyService } from '../../core/privacy/privacy.service';
import { Icon } from '../../shared/icon/icon';
import { IconName } from '../../shared/icon/icon-names';
import { Logo } from '../../shared/logo/logo';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { PrivacyNoticeSheet } from './notice-sheet';

interface Point {
  readonly key: string;
  readonly icon: IconName;
}

/** Vier Punkte wie im Artboard „Datenschutz“ (docs/04 §5.2); der Volltext steht im Sheet. */
const POINTS: readonly Point[] = [
  { key: 'storage', icon: 'storage' },
  { key: 'ai', icon: 'ai' },
  { key: 'sharing', icon: 'shield-check' },
  { key: 'reminders', icon: 'bell' },
];

/**
 * Bestätigung der Datenschutzhinweise vor der Nutzung (FA-AUTH-06, #45): bei der ersten Anmeldung und nach jeder
 * neuen Fassung. Bestätigen erst nach dem Häkchen; Ablehnen meldet nach Rückfrage ab. Die Bestätigung braucht eine
 * Verbindung, danach geht es zum ursprünglichen Ziel.
 */
@Component({
  selector: 'gp-consent',
  imports: [Button, Icon, Logo, TranslatePipe],
  template: `
    <main class="consent">
      <gp-logo class="logo" />
      <h1 class="title">
        {{ (renewal() ? 'privacy.consent.renewalTitle' : 'privacy.consent.title') | translate }}
      </h1>
      @if (renewal()) {
        <p class="lead">
          {{
            'privacy.consent.renewalHint' | translate: { version: privacy.notice()?.noticeVersion }
          }}
        </p>
      }

      <ul class="points">
        @for (point of points; track point.key) {
          <li class="point">
            <span class="icon"><gp-icon [name]="point.icon" /></span>
            <span>
              <strong class="point-title">{{
                'privacy.consent.points.' + point.key + '.title' | translate
              }}</strong>
              <span class="point-text">{{
                'privacy.consent.points.' + point.key + '.text' | translate
              }}</span>
            </span>
          </li>
        }
      </ul>

      @if (privacy.notice(); as notice) {
        <button gpButton="secondary" type="button" class="read" (click)="openNotice()">
          {{ 'privacy.consent.readNotice' | translate }}
        </button>
      } @else if (loadFailed()) {
        <p class="error" role="alert">{{ 'privacy.consent.loadFailed' | translate }}</p>
        <button gpButton="secondary" type="button" class="read" (click)="load()">
          {{ 'privacy.consent.retry' | translate }}
        </button>
      }

      <label class="agree">
        <input
          type="checkbox"
          [checked]="agreed()"
          (change)="agreed.set($any($event.target).checked)"
        />
        <span>{{ 'privacy.consent.agree' | translate }}</span>
      </label>

      @if (message(); as text) {
        <p class="error" role="alert">{{ text | translate }}</p>
      }

      <div class="actions">
        <button gpButton="secondary" type="button" (click)="decline()">
          {{ 'privacy.consent.decline' | translate }}
        </button>
        <button gpButton type="button" [disabled]="!canConfirm()" (click)="confirm()">
          {{ 'privacy.consent.confirm' | translate }}
        </button>
      </div>
    </main>
  `,
  styles: `
    @use 'breakpoints' as bp;

    .consent {
      display: grid;
      align-content: start;
      gap: var(--gp-space-4);
      max-width: 36rem;
      min-height: 100dvh;
      margin: 0 auto;
      padding: var(--gp-page-margin);
      padding-top: calc(var(--gp-page-margin) + env(safe-area-inset-top));
      padding-bottom: 0;
    }

    @include bp.from(bp.$medium) {
      .consent {
        align-content: center;
      }
    }

    .logo {
      --gp-logo-size: 40px;

      color: var(--gp-color-action);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead,
    .point-text {
      color: var(--gp-color-text-secondary);
    }

    .points {
      display: grid;
      gap: var(--gp-space-3);
    }

    .point {
      display: flex;
      gap: var(--gp-space-3);
      align-items: start;
    }

    .icon {
      display: grid;
      flex: none;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
    }

    .point-title {
      display: block;
      color: var(--gp-color-text-strong);
    }

    .point-text {
      display: block;
      font: var(--gp-text-body-s);
    }

    .read {
      justify-self: start;
    }

    .agree {
      display: flex;
      gap: var(--gp-space-3);
      align-items: center;
      min-height: var(--gp-touch-min);
      cursor: pointer;
    }

    .agree input {
      flex: none;
      width: 24px;
      height: 24px;
      accent-color: var(--gp-color-action);
    }

    .error {
      color: var(--gp-color-error-text);
      font: var(--gp-text-body-s);
    }

    /* Unten fest stehend, damit die Entscheidung auf dem Smartphone immer erreichbar ist */
    .actions {
      position: sticky;
      bottom: 0;
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
      justify-content: end;
      padding: var(--gp-space-3) 0 calc(var(--gp-page-margin) + env(safe-area-inset-bottom));
      background: var(--gp-color-ground);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Consent {
  protected readonly privacy = inject(PrivacyService);
  private readonly signOutService = inject(SignOutService);
  private readonly confirmService = inject(ConfirmService);
  private readonly sheets = inject(SheetService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);

  /** Ziel nach der Bestätigung (Query-Parameter), nur innerhalb der App. */
  readonly returnUrl = input<string>();

  protected readonly points = POINTS;
  protected readonly agreed = signal(false);
  protected readonly busy = signal(false);
  protected readonly loadFailed = signal(false);
  protected readonly message = signal<string | null>(null);

  /** Die Person hat schon einer älteren Fassung zugestimmt. */
  protected readonly renewal = computed(
    () => (this.privacy.status()?.acceptedVersion ?? null) !== null,
  );
  protected readonly canConfirm = computed(
    () => this.agreed() && !this.busy() && this.privacy.notice() !== null,
  );

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    this.loadFailed.set(false);
    try {
      const [notice] = await Promise.all([
        this.privacy.loadNotice(),
        this.privacy.loadStatus().catch(() => null),
      ]);
      this.loadFailed.set(notice === null);
    } catch {
      this.loadFailed.set(true);
    }
  }

  protected openNotice(): void {
    const notice = this.privacy.notice();
    if (!notice) return;
    this.sheets.open(PrivacyNoticeSheet, {
      label: this.translate.instant('privacy.consent.noticeLabel') as string,
      data: notice,
    });
  }

  protected async confirm(): Promise<void> {
    const notice = this.privacy.notice();
    if (!notice || !this.canConfirm()) return;
    this.busy.set(true);
    this.message.set(null);
    try {
      const first = !this.renewal();
      await this.privacy.accept(notice.noticeVersion);
      // Nach der ersten Bestätigung führt die App ins Erstgespräch (#112, FA-ONB-01), außer ein Link (etwa zu
      // einem geteilten Homegym) hat ein eigenes Ziel
      const target = safeTarget(this.returnUrl());
      await this.router.navigateByUrl(first && target === '/' ? '/onboarding' : target);
    } catch (error) {
      this.agreed.set(false);
      this.message.set(messageFor(error));
    } finally {
      this.busy.set(false);
    }
  }

  protected async decline(): Promise<void> {
    const leave = await this.confirmService.confirm({
      title: this.translate.instant('privacy.consent.declineTitle') as string,
      message: this.translate.instant('privacy.consent.declineMessage') as string,
      confirmLabel: this.translate.instant('privacy.consent.declineConfirm') as string,
      cancelLabel: this.translate.instant('privacy.consent.declineCancel') as string,
    });
    if (leave) await this.signOutService.signOut();
  }
}

/** Nur Pfade dieser App, nie fremde Adressen oder die Abfrage selbst. */
function safeTarget(target: string | undefined): string {
  if (
    !target ||
    !target.startsWith('/') ||
    target.startsWith('//') ||
    target.startsWith('/consent')
  )
    return '/';
  return target;
}

function messageFor(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'privacy.consent.offline';
    if ((error.error as { errorKey?: string } | null)?.errorKey === CONSENT_OUTDATED_KEY)
      return 'privacy.consent.outdated';
  }
  return 'privacy.consent.failed';
}
