import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { countdown, groupCode } from '../../core/rivals/rival-pairing';
import { Icon } from '../../shared/icon/icon';
import { ConnectFlow } from './connect-flow';

/**
 * „Meinen Code zeigen“ (#117, Artboards `Verbinden` und `VerbindenPausiert`, docs/04 §5.22): Name, QR-Code auf rein
 * weißer Fläche mit ruhig ablaufendem Ring (bei reduzierter Bewegung nur „wechselt laufend“), darunter der Zahlencode
 * mit Restzeit. Ausgeblendet, pausiert oder begrenzt ersetzt eine neutrale Fläche den Code; Antippen zeigt ihn wieder.
 * Ab Stufe M stehen QR-Code und Zahlencode nebeneinander in einer zentrierten Karte.
 */
@Component({
  selector: 'gp-rival-code-display',
  imports: [Icon, TranslatePipe],
  template: `
    @let state = flow.display();
    <div class="card">
      <div class="owner">
        <span class="label">{{ 'rivals.connect.show.yourCode' | translate }}</span>
        <span class="name" data-testid="rival-code-name">{{ name() }}</span>
      </div>
      <div class="pair">
        <div class="frame">
          @if (state === 'visible' && !reducedMotion()) {
            @for (cycle of [flow.cycle()]; track cycle) {
              <svg class="ring" aria-hidden="true" viewBox="0 0 288 288">
                <rect class="track" x="2" y="2" width="284" height="284" rx="26" />
                <rect
                  class="count"
                  x="2"
                  y="2"
                  width="284"
                  height="284"
                  rx="26"
                  pathLength="1000"
                />
              </svg>
            }
          }
          @if (state === 'visible' && flow.qr(); as qr) {
            <div class="surface" data-testid="rival-code-qr">
              <svg
                role="img"
                class="qr"
                shape-rendering="crispEdges"
                [attr.viewBox]="'0 0 ' + qr.size + ' ' + qr.size"
                [attr.aria-label]="'rivals.connect.show.qrLabel' | translate"
              >
                <path [attr.d]="qr.path" />
              </svg>
            </div>
          } @else {
            <button
              type="button"
              class="surface veil"
              data-testid="rival-code-veil"
              [disabled]="state === 'waiting' || state === 'scanned'"
              (click)="flow.showCode()"
            >
              @switch (state) {
                @case ('paused') {
                  <gp-icon name="play" class="veil-icon" />
                  <span class="veil-title">{{ 'rivals.connect.show.paused' | translate }}</span>
                  <span>{{ 'rivals.connect.show.pausedAction' | translate }}</span>
                }
                @case ('limited') {
                  <span class="veil-title">{{
                    'rivals.connect.show.limitedTitle' | translate
                  }}</span>
                  <span>{{
                    (retryMinutes()
                      ? 'rivals.connect.show.limited'
                      : 'rivals.connect.show.limitedSoon'
                    ) | translate: { minutes: retryMinutes() }
                  }}</span>
                }
                @case ('failed') {
                  <span class="veil-title">{{ 'rivals.connect.show.failed' | translate }}</span>
                  <span>{{ 'rivals.connect.show.failedAction' | translate }}</span>
                }
                @case ('waiting') {
                  <span>{{ 'rivals.connect.show.loading' | translate }}</span>
                }
                @default {
                  <span class="veil-title">{{ 'rivals.connect.show.hidden' | translate }}</span>
                  @if (state === 'hidden') {
                    <span>{{ 'rivals.connect.show.hiddenAction' | translate }}</span>
                  }
                }
              }
            </button>
          }
        </div>
        <div class="numbers">
          @if (state === 'visible' && flow.code(); as code) {
            <span
              class="code gp-num"
              role="img"
              data-testid="rival-code-number"
              [attr.aria-label]="
                'rivals.connect.show.codeLabel' | translate: { digits: spelled(code) }
              "
              >{{ group(code) }}</span
            >
            <span class="meta gp-num">
              {{
                (reducedMotion()
                  ? 'rivals.connect.show.rotatingReduced'
                  : 'rivals.connect.show.rotating'
                ) | translate
              }}
              ·
              {{ 'rivals.connect.show.codeValid' | translate: { time: codeTime() } }}
            </span>
          } @else {
            <span class="code gp-num" aria-hidden="true">– – – – – –</span>
            @if (state === 'paused') {
              <span class="meta">{{ 'rivals.connect.show.pausedNote' | translate }}</span>
            }
          }
        </div>
      </div>
      <p class="personal">
        <strong>{{ 'rivals.connect.show.personalLead' | translate }}</strong>
        {{ 'rivals.connect.show.personal' | translate }}
      </p>
      @if (dark()) {
        <p class="bright" data-testid="rival-code-brightness">
          <gp-icon name="brightness" />{{ 'rivals.connect.show.brightness' | translate }}
        </p>
      }
    </div>
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: block;
    }
    .card {
      display: grid;
      gap: var(--gp-space-4);
      justify-items: center;
    }
    .owner {
      display: grid;
      gap: 2px;
      justify-items: center;
    }
    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
    .name {
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }
    .pair {
      display: grid;
      gap: var(--gp-space-4);
      justify-items: center;
      align-items: center;
    }
    .frame {
      position: relative;
      width: 288px;
      height: 288px;
    }
    .ring {
      position: absolute;
      inset: 0;
      fill: none;
      stroke-width: 3;
    }
    .track {
      stroke: var(--gp-color-control);
    }
    .count {
      stroke: var(--gp-color-action);
      stroke-linecap: round;
      stroke-dasharray: 1000 1000;
      animation: drain 10s linear forwards;
    }
    @keyframes drain {
      from {
        stroke-dashoffset: 0;
      }
      to {
        stroke-dashoffset: 1000;
      }
    }
    .surface {
      position: absolute;
      inset: 12px;
      display: grid;
      place-items: center;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-code-surface);
      box-shadow: var(--gp-glow-action-soft);
    }
    .qr {
      display: block;
      width: 240px;
      height: 240px;
      fill: var(--gp-color-code-module);
    }
    .veil {
      display: flex;
      flex-direction: column;
      gap: var(--gp-space-2);
      align-items: center;
      justify-content: center;
      padding: var(--gp-space-4);
      border: 0;
      background: var(--gp-color-code-hidden);
      color: var(--gp-color-code-hidden-text);
      font: var(--gp-text-body-s);
      text-align: center;
      cursor: pointer;
    }
    .veil:disabled {
      cursor: default;
    }
    .veil:focus-visible {
      outline: 3px solid var(--gp-color-action);
      outline-offset: 3px;
    }
    .veil-title {
      font-size: 17px;
      font-weight: 700;
    }
    .veil-icon {
      width: 40px;
      height: 40px;
    }
    .numbers {
      display: grid;
      gap: var(--gp-space-1);
      justify-items: center;
      text-align: center;
    }
    .code {
      font: var(--gp-text-metric-l);
      letter-spacing: 0.14em;
      color: var(--gp-color-text-strong);
      text-shadow: var(--gp-glow-text);
      white-space: nowrap;
    }
    .meta {
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-muted);
    }
    .personal {
      margin: 0;
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-text-secondary);
      text-align: center;
      max-width: 560px;
    }
    .personal strong {
      color: var(--gp-color-text);
    }
    .bright {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-notice-text);
    }
    /* Tablet und Desktop (ab Stufe M): QR-Code und Zahlencode nebeneinander in einer zentrierten Karte */
    @include bp.from(bp.$medium) {
      .card {
        max-width: 760px;
        margin-inline: auto;
        padding: var(--gp-space-4);
        border-radius: var(--gp-radius-l);
        background: var(--gp-color-surface);
        box-shadow: var(--gp-glow-action-soft);
      }
      .pair {
        grid-template-columns: auto auto;
        gap: var(--gp-space-4);
      }
      .numbers {
        justify-items: start;
        text-align: start;
      }
      .code {
        font-size: 44px;
      }
      .meta {
        max-width: 16em;
        white-space: normal;
      }
    }
    @include bp.from(bp.$large) {
      .card {
        padding: var(--gp-space-6);
      }
      .pair {
        gap: var(--gp-space-8);
      }
      .code {
        font-size: 64px;
      }
      .meta {
        max-width: none;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class RivalCodeDisplay {
  readonly name = input.required<string>();
  readonly dark = input(false);
  readonly reducedMotion = input(false);

  protected readonly flow = inject(ConnectFlow);
  protected readonly codeTime = computed(() => countdown(this.flow.codeRemaining()));
  protected readonly retryMinutes = computed(() => {
    const seconds = this.flow.retryAfter();
    return seconds ? Math.ceil(seconds / 60) : 0;
  });

  protected group(code: string): string {
    return groupCode(code);
  }

  /** Für Screenreader ziffernweise: „4 8 2 9 1 3“. */
  protected spelled(code: string): string {
    return code.split('').join(' ');
  }
}
