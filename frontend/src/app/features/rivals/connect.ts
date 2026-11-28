import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { CONNECT_PATH, tokenFromFragment } from '../../core/rivals/rival-pairing';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { type SegmentOption, Segmented } from '../../shared/ui/form/segmented';
import { type SheetHandle, SheetService } from '../../shared/ui/sheet/sheet.service';
import { RivalCodeDisplay } from './code-display';
import { RivalCodeEntry } from './code-entry';
import { ConnectFlow, type ConnectTab } from './connect-flow';
import { RivalPairingSheet } from './pairing-sheet';
import { RivalScanner } from './scanner';

/** Kamera: Rückkamera, sonst irgendeine (Frontkamera an Tablet und Laptop). */
const CAMERA: MediaStreamConstraints = {
  audio: false,
  video: { facingMode: { ideal: 'environment' } },
};

type CameraProblem = 'denied' | 'missing' | null;

/**
 * „Kontrahent hinzufügen“ (#117, docs/04 §5.22, docs/07 11.7 bis 11.13): Segmentschalter „Meinen Code zeigen“
 * (Voreinstellung) und „Code scannen“. Erreichbar nur mit Einwilligung bei eingeschaltetem Modus (Guards aus #115);
 * offline ist der ganze Bereich gesperrt. Der Code verschwindet, sobald die App nicht im Vordergrund ist; die Kamera
 * startet nur nach „Kamera öffnen“ und ist nach dem Scan, beim Schließen und im Hintergrund aus. Ein Link aus der
 * Kamera-App (`/rivals/connect#<token>`) wird sofort aus der Adresse entfernt und eingelöst.
 */
@Component({
  selector: 'gp-rival-connect',
  imports: [Button, Icon, RivalCodeDisplay, RivalCodeEntry, RivalScanner, Segmented, TranslatePipe],
  providers: [ConnectFlow, WakeLockService],
  host: {
    '(document:visibilitychange)': 'onVisibility()',
    '(window:blur)': 'flow.hideCode()',
  },
  template: `
    @if (offline()) {
      <div class="offline" role="status" data-testid="rival-connect-offline">
        <gp-icon name="cloud-off" class="offline-icon" />
        <h2 class="title">{{ 'rivals.connect.offline.title' | translate }}</h2>
        <p class="text">{{ 'rivals.connect.offline.text' | translate }}</p>
      </div>
    } @else {
      <div class="connect">
        @if (!(flow.tab() === 'scan' && flow.scanView() === 'code')) {
          <gp-segmented
            class="tabs"
            data-testid="rival-connect-tabs"
            [label]="'rivals.connect.tabs.label' | translate"
            [options]="tabs()"
            [value]="flow.tab()"
            (valueChange)="selectTab($event)"
          />
        }
        @if (flow.tab() === 'show') {
          <gp-rival-code-display
            [name]="name()"
            [dark]="dark()"
            [reducedMotion]="reducedMotion()"
          />
        } @else {
          @switch (flow.scanView()) {
            @case ('code') {
              <div class="code-view">
                <button
                  gpButton="text"
                  type="button"
                  class="back"
                  data-testid="rival-code-back"
                  (click)="flow.scanView.set('start')"
                >
                  <gp-icon name="chevron-left" />{{ 'rivals.connect.code.back' | translate }}
                </button>
                <h2 class="title">{{ 'rivals.connect.code.title' | translate }}</h2>
                @for (attempt of [flow.codeAttempt()]; track attempt) {
                  <gp-rival-code-entry [busy]="!!flow.pairing()" (code)="redeemCode($event)" />
                }
              </div>
            }
            @default {
              <div class="scan-start">
                <div class="illustration" aria-hidden="true">
                  <svg viewBox="0 0 120 120">
                    <path
                      d="M8 34V16a8 8 0 0 1 8-8h18M86 8h18a8 8 0 0 1 8 8v18M112 86v18a8 8 0 0 1-8 8H86M34 112H16a8 8 0 0 1-8-8V86"
                    />
                  </svg>
                  <gp-icon name="qr-code" class="illustration-icon" />
                </div>
                <h2 class="title">{{ 'rivals.connect.scan.title' | translate }}</h2>
                <p class="text">{{ 'rivals.connect.scan.text' | translate }}</p>
                @if (cameraProblem(); as problem) {
                  <p class="notice" role="status" data-testid="rival-scan-problem">
                    {{ 'rivals.connect.scan.' + problem | translate }}
                  </p>
                }
                <div class="actions">
                  <button
                    gpButton
                    type="button"
                    data-testid="rival-scan-open"
                    [disabled]="opening()"
                    (click)="openCamera()"
                  >
                    <gp-icon name="camera" />{{ 'rivals.connect.scan.open' | translate }}
                  </button>
                  <button
                    gpButton="text"
                    type="button"
                    data-testid="rival-scan-enter-code"
                    (click)="enterCode()"
                  >
                    {{ 'rivals.connect.scan.enterCode' | translate }}
                  </button>
                </div>
              </div>
            }
          }
        }
      </div>
      @if (camera(); as stream) {
        <gp-rival-scanner
          [stream]="stream"
          (token)="redeemToken($event)"
          (closed)="closeCamera()"
          (enterCode)="enterCode()"
        />
      }
    }
  `,
  styles: `
    :host {
      display: block;
    }
    .connect {
      display: grid;
      gap: var(--gp-space-4);
      max-width: 760px;
      margin-inline: auto;
    }
    .tabs {
      display: block;
      max-width: 480px;
      width: 100%;
      justify-self: center;
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .text {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .scan-start {
      display: grid;
      gap: var(--gp-space-4);
      justify-items: center;
      text-align: center;
      max-width: 480px;
      margin-inline: auto;
    }
    .illustration {
      position: relative;
      display: grid;
      place-items: center;
      width: 180px;
      height: 180px;
      margin-top: var(--gp-space-6);
      border-radius: var(--gp-radius-xl);
      background: var(--gp-color-surface);
      box-shadow: var(--gp-glow-action-soft);
    }
    .illustration svg {
      position: absolute;
      width: 120px;
      height: 120px;
      fill: none;
      stroke: var(--gp-color-action);
      stroke-width: 4;
      stroke-linecap: round;
    }
    .illustration-icon {
      width: 56px;
      height: 56px;
      color: var(--gp-color-action-text);
    }
    .notice {
      margin: 0;
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-notice-tint);
      color: var(--gp-color-notice-text);
    }
    .actions {
      display: grid;
      gap: var(--gp-space-2);
      width: 100%;
    }
    .code-view {
      display: grid;
      gap: var(--gp-space-4);
    }
    .back {
      justify-self: start;
    }
    .offline {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: center;
      max-width: 480px;
      margin: var(--gp-space-8) auto 0;
      text-align: center;
    }
    .offline-icon {
      width: 48px;
      height: 48px;
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalConnect {
  protected readonly flow = inject(ConnectFlow);
  private readonly document = inject(DOCUMENT);
  private readonly account = inject(AccountService);
  private readonly preferences = inject(PreferencesService);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);
  protected readonly offline = inject(ConnectivityService).offline;

  protected readonly camera = signal<MediaStream | null>(null);
  protected readonly opening = signal(false);
  protected readonly cameraProblem = signal<CameraProblem>(null);
  private sheet: SheetHandle<void> | null = null;

  protected readonly name = computed(() => this.account.account()?.name ?? '');
  protected readonly tabs = computed<readonly SegmentOption[]>(() => {
    this.preferences.language();
    return [
      { value: 'show', label: this.translate.instant('rivals.connect.tabs.show') },
      { value: 'scan', label: this.translate.instant('rivals.connect.tabs.scan') },
    ];
  });
  /** Dunkles Design: Hinweis „Bildschirm hell stellen“ (eine Web-App kann die Helligkeit nicht anheben). */
  protected readonly dark = computed(() => {
    const theme = this.preferences.theme();
    return (
      theme === 'dark' || (theme === 'system' && !this.matches('(prefers-color-scheme: light)'))
    );
  });
  protected readonly reducedMotion = computed(
    () => this.preferences.reduceMotion() || this.matches('(prefers-reduced-motion: reduce)'),
  );

  constructor() {
    // Token aus dem Link der Kamera-App sofort aus der Adresse und der Historie entfernen
    const location = this.document.location;
    const token = tokenFromFragment(location.hash);
    if (location.hash) {
      this.document.defaultView?.history.replaceState(
        this.document.defaultView.history.state,
        '',
        CONNECT_PATH + location.search,
      );
    }

    this.flow.start();
    if (token) {
      this.flow.tab.set('scan');
      void this.flow.redeem({ token }, 'link');
    }

    // Offline ist der ganze Bereich gesperrt: Code weg, Kamera aus; wieder online erscheint der eigene Code
    effect(() => {
      const offline = this.offline();
      untracked(() => {
        if (offline) {
          this.flow.hideCode();
          this.closeCamera();
        } else if (this.flow.tab() === 'show' && !this.flow.pairing()) {
          this.flow.showCode();
        }
      });
    });

    // Sheet bei beiden Personen, sobald ein Vorgang besteht; schließt es die Person, zieht das die Zustimmung zurück
    effect(() => {
      const open = this.flow.pairing() !== null;
      untracked(() => (open ? this.openSheet() : this.closeSheet()));
    });

    inject(DestroyRef).onDestroy(() => {
      this.closeCamera();
      this.closeSheet();
      this.flow.stop();
    });
  }

  protected selectTab(tab: string | null): void {
    if (tab === 'show' || tab === 'scan') {
      this.cameraProblem.set(null);
      this.flow.selectTab(tab as ConnectTab);
    }
  }

  protected onVisibility(): void {
    if (this.document.visibilityState === 'visible') return;
    this.flow.hideCode();
    // Kamera nie im Hintergrund
    if (this.camera()) {
      this.closeCamera();
      this.flow.scanView.set('start');
    }
  }

  /** „Kamera öffnen“: erst jetzt fragt der Browser nach der Freigabe. */
  protected async openCamera(): Promise<void> {
    const media = this.document.defaultView?.navigator.mediaDevices;
    this.cameraProblem.set(null);
    if (!media?.getUserMedia) {
      this.cameraProblem.set('missing');
      return;
    }
    this.opening.set(true);
    try {
      const stream = await media.getUserMedia(CAMERA);
      if (this.flow.tab() !== 'scan' || this.document.visibilityState === 'hidden') {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      this.camera.set(stream);
      this.flow.scanView.set('camera');
    } catch (error) {
      const name = (error as { name?: string } | null)?.name;
      this.cameraProblem.set(
        name === 'NotAllowedError' || name === 'SecurityError' ? 'denied' : 'missing',
      );
    } finally {
      this.opening.set(false);
    }
  }

  protected closeCamera(): void {
    const stream = this.camera();
    stream?.getTracks().forEach((track) => track.stop());
    this.camera.set(null);
    if (this.flow.scanView() === 'camera') this.flow.scanView.set('start');
  }

  protected enterCode(): void {
    this.closeCamera();
    this.flow.scanView.set('code');
  }

  protected redeemToken(token: string): void {
    this.closeCamera();
    void this.flow.redeem({ token }, 'qr');
  }

  protected redeemCode(code: string): void {
    void this.flow.redeem({ code }, 'code');
  }

  private matches(query: string): boolean {
    return this.document.defaultView?.matchMedia?.(query).matches ?? false;
  }

  private openSheet(): void {
    if (this.sheet) return;
    const handle = this.sheets.open<void, ConnectFlow>(RivalPairingSheet, {
      label: this.translate.instant('rivals.connect.sheet.label'),
      data: this.flow,
    });
    this.sheet = handle;
    void handle.result.then(() => {
      if (this.sheet !== handle) return;
      this.sheet = null;
      // Von der Person geschlossen (Zurück, Hintergrund, Esc): wie „Abbrechen“
      const view = this.flow.pairing();
      if (!view) return;
      if (view.phase === 'success') void this.flow.finish();
      else if (view.phase === 'error') this.flow.retry();
      else void this.flow.cancel();
    });
  }

  private closeSheet(): void {
    const handle = this.sheet;
    this.sheet = null;
    handle?.close();
  }
}
