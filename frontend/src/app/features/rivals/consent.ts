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
import { FormatService } from '../../core/format/format.service';
import { LocaleService } from '../../core/i18n/locale.service';
import { PushService } from '../../core/notifications/push.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { afterConsent } from '../../core/rivals/rival';
import { RivalPreview, RivalService } from '../../core/rivals/rival.service';
import { Icon } from '../../shared/icon/icon';
import { InstallHint } from '../../shared/install/install-hint';
import { Button } from '../../shared/ui/button/button';
import { Switch } from '../../shared/ui/form/switch';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';
import { ToastService } from '../../shared/ui/toast/toast.service';

type Step = 1 | 2 | 3;

const SHARED = ['sharedName', 'sharedStart', 'sharedRecord', 'sharedReactions'] as const;
const NEVER = ['neverGym', 'neverEnd', 'neverBody', 'neverCoach'] as const;

/**
 * Einschalten des Kontrahenten-Modus in drei Schritten (#115, docs/04 §5.23, docs/07 11.4 bis 11.6; Artboards
 * `KontrahentenEinwilligung`, `…2`, `…3`): was geteilt wird und was nie, die Vorschau mit dem echten Namen und dem
 * Schalter „Wert bei Bestleistungen mitteilen“, eine Beispielreaktion in der eigenen Form (Text vom Server). Erst
 * „Zustimmen und einschalten“ schreibt etwas; danach die Erlaubnis für Benachrichtigungen bzw. auf dem iPhone ohne
 * Installation der Hinweis zum Home-Bildschirm. Mit `?next=connect` geht es danach gleich zum Verbinden (#117).
 */
@Component({
  selector: 'gp-rival-consent',
  imports: [Button, Icon, InstallHint, OnlineOnly, RouterLink, Switch, TranslatePipe],
  template: `
    @let current = step();
    <div class="flow">
      <div
        class="dots"
        role="img"
        [attr.aria-label]="'rivals.consent.progress' | translate: { step: current }"
      >
        @for (n of steps; track n) {
          <span class="dot" [class.current]="n === current" [class.done]="n < current"></span>
        }
      </div>
      <p class="eyebrow">{{ 'rivals.consent.step' | translate: { step: current } }}</p>

      @if (rivals.status() === 'excluded') {
        <p class="notice" role="status" data-testid="rival-consent-excluded">
          {{ 'rivals.consent.excluded' | translate }}
        </p>
      } @else if (finished()) {
        <h2 class="title">{{ 'rivals.consent.enabled' | translate }}</h2>
        <p class="text">{{ 'rivals.consent.notificationsHint' | translate }}</p>
        <gp-install-hint />
        <div class="actions">
          <button gpButton type="button" data-testid="rival-consent-continue" (click)="leave()">
            {{ 'rivals.consent.next' | translate }}
          </button>
        </div>
      } @else {
        @switch (current) {
          @case (1) {
            <h2 class="title">{{ 'rivals.consent.step1.title' | translate }}</h2>
            @if (rivals.status() === 'outdated') {
              <p class="notice" role="status" data-testid="rival-consent-outdated">
                {{ 'rivals.consent.outdated' | translate }}
              </p>
            }
            <section class="block shared" aria-labelledby="rival-consent-shared">
              <h3 id="rival-consent-shared" class="label">
                {{ 'rivals.consent.step1.shared' | translate }}
              </h3>
              <ul class="items" role="list">
                @for (key of shared; track key) {
                  <li>
                    <gp-icon name="check" />
                    {{ 'rivals.consent.step1.' + key | translate }}
                  </li>
                }
              </ul>
            </section>
            <section class="block never" aria-labelledby="rival-consent-never">
              <h3 id="rival-consent-never" class="label">
                {{ 'rivals.consent.step1.never' | translate }}
              </h3>
              <ul class="items" role="list">
                @for (key of never; track key) {
                  <li>
                    <gp-icon name="blocked" />
                    {{ 'rivals.consent.step1.' + key | translate }}
                  </li>
                }
              </ul>
            </section>
            <p class="text">{{ 'rivals.consent.step1.note' | translate }}</p>
            <div class="actions">
              <button gpButton type="button" data-testid="rival-consent-next" (click)="go(2)">
                {{ 'rivals.consent.next' | translate }}
              </button>
              <button gpButton="text" type="button" (click)="leave()">
                {{ 'rivals.consent.cancel' | translate }}
              </button>
            </div>
          }
          @case (2) {
            <h2 class="title">{{ 'rivals.consent.step2.title' | translate }}</h2>
            <p class="text">{{ 'rivals.consent.step2.intro' | translate }}</p>
            <figure class="notification" data-testid="rival-consent-notification">
              <div class="notification-head">
                <span class="app">{{ 'rivals.consent.step2.app' | translate }}</span>
                <span class="when">{{ 'rivals.consent.step2.now' | translate }}</span>
              </div>
              <p class="notification-text">
                <strong>{{ name() }}</strong>
                {{ 'rivals.consent.step2.started' | translate }}
              </p>
            </figure>
            <p class="hint">{{ 'rivals.consent.step2.nameHint' | translate }}</p>
            <div class="switch">
              <gp-switch
                data-testid="rival-consent-share-values"
                [label]="'rivals.consent.step2.shareValues' | translate"
                [hint]="'rivals.consent.step2.shareValuesHint' | translate: { value: example() }"
                [value]="shareValues()"
                (valueChange)="shareValues.set($event)"
              />
            </div>
            <div class="actions">
              <button gpButton type="button" data-testid="rival-consent-next" (click)="go(3)">
                {{ 'rivals.consent.next' | translate }}
              </button>
              <button gpButton="text" type="button" (click)="go(1)">
                {{ 'rivals.consent.back' | translate }}
              </button>
            </div>
          }
          @case (3) {
            <h2 class="title">{{ 'rivals.consent.step3.title' | translate }}</h2>
            <p class="text">{{ 'rivals.consent.step3.intro' | translate }}</p>
            <section class="block example" aria-labelledby="rival-consent-example">
              <h3 id="rival-consent-example" class="label">
                {{ 'rivals.consent.step3.example' | translate }}
              </h3>
              @if (preview(); as p) {
                <div class="reaction" data-testid="rival-consent-reaction">
                  <span class="avatar" aria-hidden="true">{{ p.sender.charAt(0) }}</span>
                  <div>
                    <p class="sender">
                      {{ 'rivals.consent.step3.reacts' | translate: { name: p.sender } }}
                    </p>
                    <p class="reaction-text">{{ p.reaction }}</p>
                  </div>
                </div>
                <p class="hint" data-testid="rival-consent-form">
                  {{ p.form }} ·
                  <a routerLink="/profile">{{
                    'rivals.consent.step3.changeProfile' | translate
                  }}</a>
                </p>
              } @else {
                <p class="hint">
                  {{
                    (previewFailed() ? 'rivals.consent.previewFailed' : 'shell.loading') | translate
                  }}
                </p>
              }
            </section>
            <p class="text">{{ 'rivals.consent.step3.note' | translate }}</p>
            @if (offline()) {
              <p class="hint" role="status">{{ 'rivals.consent.offline' | translate }}</p>
            }
            <div class="actions">
              <button
                gpButton
                type="button"
                data-testid="rival-consent-agree"
                gpOnlineOnly
                [disabled]="busy() || offline()"
                (click)="agree()"
              >
                {{ 'rivals.consent.agree' | translate }}
              </button>
              <button gpButton="text" type="button" (click)="go(2)">
                {{ 'rivals.consent.back' | translate }}
              </button>
            </div>
          }
        }
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .flow {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 640px;
    }

    .dots {
      display: flex;
      gap: var(--gp-space-1);
      align-items: center;
    }

    .dot {
      width: 8px;
      height: 8px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-outline);
    }

    .dot.done {
      background: var(--gp-color-action);
    }

    .dot.current {
      width: 28px;
      background: var(--gp-color-action);
    }

    .eyebrow,
    .label {
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-secondary);
    }

    .eyebrow,
    .shared .label {
      color: var(--gp-color-action-text);
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }

    .text,
    .hint,
    .notice {
      margin: 0;
    }

    .text {
      color: var(--gp-color-text-secondary);
    }

    .hint {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }

    .notice {
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-notice-tint);
      color: var(--gp-color-notice-text);
    }

    .block {
      display: grid;
      gap: var(--gp-space-2);
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .shared {
      box-shadow: inset 0 0 0 1px var(--gp-color-action-tint);
    }

    .items {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .items li {
      display: flex;
      gap: var(--gp-space-2);
      align-items: flex-start;
      color: var(--gp-color-text);
    }

    .shared gp-icon {
      color: var(--gp-color-action-text);
    }

    .never li {
      color: var(--gp-color-text-secondary);
    }

    .notification {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface-alt);
    }

    .notification-head {
      display: flex;
      justify-content: space-between;
      font: var(--gp-text-label);
      color: var(--gp-color-text-secondary);
    }

    .notification-text,
    .sender,
    .reaction-text {
      margin: 0;
    }

    .reaction {
      display: flex;
      gap: var(--gp-space-3);
      align-items: center;
    }

    .avatar {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      flex: none;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      font: var(--gp-text-title-m);
    }

    .sender {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }

    .reaction-text {
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }

    .switch {
      padding: var(--gp-space-1) var(--gp-space-4);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }

    a {
      color: var(--gp-color-action-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalConsent implements OnInit {
  /** `connect`, wenn die Person über „Kontrahent hinzufügen“ kam (Abfrageparameter). */
  readonly next = input<string | null>(null);

  protected readonly rivals = inject(RivalService);
  private readonly account = inject(AccountService);
  private readonly format = inject(FormatService);
  private readonly language = inject(LocaleService).language;
  private readonly push = inject(PushService);
  private readonly router = inject(Router);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly steps = [1, 2, 3] as const;
  protected readonly shared = SHARED;
  protected readonly never = NEVER;
  protected readonly step = signal<Step>(1);
  protected readonly shareValues = signal(true);
  protected readonly preview = signal<RivalPreview | null>(null);
  protected readonly previewFailed = signal(false);
  protected readonly busy = signal(false);
  protected readonly finished = signal(false);

  protected readonly name = computed(
    () =>
      this.preview()?.name ??
      this.account.account()?.name ??
      this.translate.instant('rivals.consent.step2.nameFallback'),
  );
  protected readonly example = computed(() => `${this.format.weight(85)} × 5`);

  ngOnInit(): void {
    // Neue Fassung oder erneutes Einschalten: die zuletzt gewählte Einstellung vorbelegen, nicht stillschweigend „an“
    const profile = this.rivals.profile();
    if (profile) this.shareValues.set(profile.shareValues);
    void this.loadPreview();
  }

  protected go(step: Step): void {
    this.step.set(step);
    if (step === 3 && !this.preview()) void this.loadPreview();
  }

  protected async agree(): Promise<void> {
    this.busy.set(true);
    try {
      await this.rivals.consent(this.shareValues());
    } catch {
      this.toasts.show(this.translate.instant('rivals.consent.failed'));
      this.busy.set(false);
      return;
    }
    this.busy.set(false);
    this.toasts.show(this.translate.instant('rivals.consent.enabled'));
    // Benachrichtigungen direkt danach erfragen (Schritt 3 hat es angekündigt); auf dem iPhone erst installieren
    const status = this.push.status();
    if (status === 'off') await this.push.enable().catch(() => undefined);
    if (status === 'ios-install') {
      this.finished.set(true);
      return;
    }
    this.leave(true);
  }

  protected leave(done = this.finished()): void {
    void this.router.navigateByUrl(done ? afterConsent(this.next()) : '/settings/rivals');
  }

  private async loadPreview(): Promise<void> {
    this.previewFailed.set(false);
    try {
      this.preview.set(await this.rivals.preview(this.language()));
    } catch {
      this.previewFailed.set(true);
    }
  }
}
