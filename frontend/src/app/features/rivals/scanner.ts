import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  ElementRef,
  OnDestroy,
  afterNextRender,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { type QrReader, createQrReader } from '../../core/rivals/qr';
import { tokenFromScan } from '../../core/rivals/rival-pairing';

/** Abstand zwischen zwei Leseversuchen. */
const SCAN_INTERVAL_MS = 150;
/** So lange bleibt „Das ist kein Gymprint-Code.“ stehen. */
const FOREIGN_HINT_MS = 2_500;

/**
 * Kamerabild beim Scannen (#117, Artboard `Scannen`, docs/07 11.12): bildschirmfüllend mit Rahmen, „Code im Rahmen
 * halten“, „Suche nach einem Gymprint-Code …“, oben „Abbrechen“, unten „Zahlencode eingeben“. Liest nur Links dieses
 * Hosts; die Kamera gibt der Bildschirm (`stream`) und stoppt sie auch. Kein Bild wird gespeichert oder gesendet.
 */
@Component({
  selector: 'gp-rival-scanner',
  imports: [TranslatePipe],
  template: `
    <div class="camera" role="region" [attr.aria-label]="'rivals.connect.scan.camera' | translate">
      <video #video class="video" muted playsinline aria-hidden="true"></video>
      <div class="shade" aria-hidden="true"></div>
      <div class="top">
        <button type="button" class="pill" data-testid="rival-scan-cancel" (click)="closed.emit()">
          {{ 'rivals.connect.scan.cancel' | translate }}
        </button>
        <span class="pill small">{{ 'rivals.connect.scan.hold' | translate }}</span>
      </div>
      <div class="target" aria-hidden="true">
        <svg viewBox="0 0 240 240">
          <path
            d="M4 56V22a18 18 0 0 1 18-18h34M184 4h34a18 18 0 0 1 18 18v34M236 184v34a18 18 0 0 1-18 18h-34M56 236H22a18 18 0 0 1-18-18v-34"
          />
        </svg>
        <span class="line"></span>
      </div>
      <p class="status" role="status" data-testid="rival-scan-status">
        {{
          (foreign() ? 'rivals.connect.scan.foreign' : 'rivals.connect.scan.searching') | translate
        }}
      </p>
      <div class="bottom">
        <button
          type="button"
          class="code-link"
          data-testid="rival-scan-code"
          (click)="enterCode.emit()"
        >
          {{ 'rivals.connect.scan.enterCode' | translate }}
        </button>
      </div>
    </div>
  `,
  styles: `
    :host {
      position: fixed;
      inset: 0;
      z-index: 1000;
      display: block;
      background: var(--gp-color-ground);
    }
    .camera {
      position: absolute;
      inset: 0;
      overflow: hidden;
    }
    .video {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }
    .shade {
      position: absolute;
      inset: 0;
      background: var(--gp-color-scrim);
      mask: radial-gradient(circle at 50% 46%, transparent 128px, var(--gp-mask-opaque) 129px);
    }
    .top {
      position: absolute;
      top: calc(env(safe-area-inset-top) + var(--gp-space-4));
      inset-inline: var(--gp-space-4);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: var(--gp-space-2);
    }
    .pill {
      min-height: var(--gp-touch-min);
      padding: 0 var(--gp-space-4);
      border: 0;
      border-radius: var(--gp-radius-full);
      background: var(--gp-glass);
      color: var(--gp-color-text);
      font: var(--gp-text-body);
      font-weight: 600;
    }
    .pill.small {
      display: inline-flex;
      align-items: center;
      min-height: 32px;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    button.pill:focus-visible,
    .code-link:focus-visible {
      outline: 3px solid var(--gp-color-action);
      outline-offset: 2px;
    }
    .target {
      position: absolute;
      left: 50%;
      top: 46%;
      width: 240px;
      height: 240px;
      transform: translate(-50%, -50%);
    }
    .target svg {
      width: 100%;
      height: 100%;
      fill: none;
      stroke: var(--gp-color-action);
      stroke-width: 5;
      stroke-linecap: round;
    }
    .line {
      position: absolute;
      inset-inline: 18px;
      top: 50%;
      height: 2px;
      background: var(--gp-color-action);
      box-shadow: var(--gp-glow-action);
      animation: sweep var(--gp-motion-breathe);
    }
    @keyframes sweep {
      0%,
      100% {
        top: 12%;
      }
      50% {
        top: 88%;
      }
    }
    .status {
      position: absolute;
      inset-inline: var(--gp-space-6);
      top: calc(46% + 140px);
      margin: 0;
      text-align: center;
      color: var(--gp-color-text);
    }
    .bottom {
      position: absolute;
      inset-inline: var(--gp-space-4);
      bottom: calc(env(safe-area-inset-bottom) + var(--gp-space-8));
    }
    .code-link {
      width: 100%;
      min-height: var(--gp-touch-training);
      border: 1px solid var(--gp-color-action);
      border-radius: var(--gp-radius-m);
      background: var(--gp-glass);
      color: var(--gp-color-action-text);
      font: var(--gp-text-body);
      font-weight: 600;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalScanner implements OnDestroy {
  /** Laufender Kamerastrom; der Bildschirm öffnet und stoppt ihn. */
  readonly stream = input.required<MediaStream>();
  /** Gymprint-Token erkannt. */
  readonly token = output<string>();
  readonly closed = output<void>();
  readonly enterCode = output<void>();

  private readonly document = inject(DOCUMENT);
  private readonly video = viewChild.required<ElementRef<HTMLVideoElement>>('video');
  protected readonly foreign = signal(false);
  private timer: ReturnType<typeof setTimeout> | null = null;
  private foreignTimer: ReturnType<typeof setTimeout> | null = null;
  private stopped = false;

  constructor() {
    afterNextRender(() => void this.run());
  }

  ngOnDestroy(): void {
    this.stopped = true;
    if (this.timer) clearTimeout(this.timer);
    if (this.foreignTimer) clearTimeout(this.foreignTimer);
  }

  private async run(): Promise<void> {
    const video = this.video().nativeElement;
    video.srcObject = this.stream();
    await video.play().catch(() => undefined);
    let reader: QrReader;
    try {
      reader = await createQrReader(this.document.defaultView);
    } catch {
      return;
    }
    const origin = this.document.location.origin;
    const step = async () => {
      if (this.stopped) return;
      const text = await reader(video).catch(() => null);
      if (this.stopped) return;
      if (text) {
        const token = tokenFromScan(text, origin);
        if (token) {
          this.stopped = true;
          this.token.emit(token);
          return;
        }
        this.showForeign();
      }
      this.timer = setTimeout(() => void step(), SCAN_INTERVAL_MS);
    };
    void step();
  }

  private showForeign(): void {
    this.foreign.set(true);
    if (this.foreignTimer) clearTimeout(this.foreignTimer);
    this.foreignTimer = setTimeout(() => this.foreign.set(false), FOREIGN_HINT_MS);
  }
}
