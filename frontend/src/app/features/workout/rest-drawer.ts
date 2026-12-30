import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  ElementRef,
  inject,
  input,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { Icon } from '../../shared/icon/icon';

/** Ab dieser Strecke in Pixeln gilt ein Wischen als Auf- oder Zuschieben. */
export const REST_DRAWER_SWIPE_PX = 40;

/**
 * Pause als Schublade in der Daumenzone: nach dem Satz fährt sie von unten aus, ein Wischen nach unten schiebt sie zu
 * einer schmalen Leiste mit der Restzeit, ein Wischen nach oben oder ein Tippen auf die Leiste öffnet sie wieder. Der
 * Griff ist zugleich eine Schaltfläche mit `aria-expanded`, damit Tastatur und Screenreader dasselbe können. Jede neue
 * Pause beginnt offen.
 */
@Component({
  selector: 'gp-rest-drawer',
  imports: [Icon, TranslatePipe],
  template: `
    <div
      class="drawer"
      data-testid="rest-drawer"
      [class.collapsed]="collapsed()"
      [class.dragging]="dragging()"
      [style.--gp-rest-drag.px]="offset()"
      (pointerdown)="down($event)"
    >
      <button
        type="button"
        class="handle"
        data-testid="rest-toggle"
        [attr.aria-expanded]="!collapsed()"
        [attr.aria-label]="collapsed() ? null : ('workout.rest.collapse' | translate)"
        (click)="toggle()"
      >
        <span class="grip" aria-hidden="true"></span>
        @if (collapsed()) {
          <span class="bar" data-testid="rest-bar">
            <span class="bar-label">{{ 'workout.rest.title' | translate }}</span>
            <span class="bar-time gp-num" data-testid="rest-bar-countdown">{{ countdown() }}</span>
            <span class="gp-sr-only">{{ 'workout.rest.expand' | translate }}</span>
            <gp-icon name="chevron-up" />
          </span>
        }
      </button>
      @if (!collapsed()) {
        <div #content class="content" [class.scrolls]="scrolls()">
          <ng-content />
        </div>
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
    }

    .drawer {
      display: flex;
      flex-direction: column;
      /* Griff, Band und Hauptaktion bleiben auch auf niedrigen Bildschirmen sichtbar; der Inhalt rollt dann */
      max-height: max(
        200px,
        calc(100dvh - 224px - env(safe-area-inset-top) - env(safe-area-inset-bottom))
      );
      padding: 0 var(--gp-space-3) var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
      /* Senkrechtes Wischen gehört der Schublade, nicht dem Scrollen der Seite */
      transform: translateY(var(--gp-rest-drag, 0));
    }

    .handle,
    .content:not(.scrolls) {
      touch-action: none;
    }

    .drawer.collapsed {
      padding-bottom: 0;
    }

    .handle {
      display: grid;
      flex: none;
      align-content: center;
      justify-items: center;
      gap: var(--gp-space-1);
      width: 100%;
      min-height: var(--gp-touch-training);
      margin: 0;
      padding: var(--gp-space-2) 0;
      border: 0;
      border-radius: var(--gp-radius-m);
      background: none;
      color: inherit;
      font: inherit;
      cursor: grab;
    }

    .grip {
      width: 40px;
      height: 4px;
      border-radius: 2px;
      background: var(--gp-color-control);
    }

    .bar {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      width: 100%;
      padding-inline: var(--gp-space-1);
      --gp-icon-size: 20px;
    }

    .bar-label {
      flex: 1;
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
      text-align: start;
      text-transform: uppercase;
      letter-spacing: 0.2em;
    }

    .bar-time {
      color: var(--gp-color-text-strong);
      font: var(--gp-text-metric-m);
    }

    .content {
      display: grid;
      gap: var(--gp-space-3);
      min-height: 0;
      overflow-y: auto;
    }

    /* Passt der Inhalt nicht, rollt er unter dem Finger; zugeschoben wird dann am Griff */
    .scrolls {
      touch-action: pan-y;
    }

    @media (prefers-reduced-motion: no-preference) {
      :host {
        animation: gp-rest-in 220ms ease-out;
      }

      .drawer:not(.dragging) {
        transition: transform 180ms ease-out;
      }

      @keyframes gp-rest-in {
        from {
          transform: translateY(100%);
          opacity: 0;
        }
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  // Nach dem Aufsetzen zählt jede Bewegung, auch wenn Finger oder Maus die Schublade verlassen
  host: {
    '(window:pointermove)': 'move($event)',
    '(window:pointerup)': 'up($event)',
    '(window:pointercancel)': 'cancel($event)',
  },
})
export class RestDrawer {
  private readonly format = inject(FormatService);

  /** Beginn der Pause; eine neue Pause öffnet die Schublade wieder. */
  readonly startedAt = input.required<string>();
  /** Restzeit in Millisekunden, für die Leiste. */
  readonly remaining = input.required<number>();

  protected readonly collapsed = signal(false);
  protected readonly dragging = signal(false);
  private readonly content = viewChild<ElementRef<HTMLElement>>('content');
  /** Der Inhalt ist höher als der Platz (niedriger Bildschirm, große Schrift). */
  protected readonly scrolls = signal(false);
  /** Verschiebung beim Ziehen; nach oben (beim Öffnen) nur angedeutet. */
  protected readonly offset = signal(0);
  protected readonly countdown = computed(() =>
    this.format.clock(Math.ceil(this.remaining() / 1000)),
  );

  private start: { id: number; y: number } | null = null;
  /** Ende des letzten Wischens: der Klick gleich danach ist kein Tippen auf den Griff. */
  private swipedAt = -Infinity;

  constructor() {
    effect(() => {
      this.startedAt();
      untracked(() => this.collapsed.set(false));
    });
    effect((onCleanup) => {
      const content = this.content()?.nativeElement;
      if (!content || typeof ResizeObserver === 'undefined') return;
      const observer = new ResizeObserver(() =>
        this.scrolls.set(content.scrollHeight > content.clientHeight + 1),
      );
      observer.observe(content);
      onCleanup(() => observer.disconnect());
    });
  }

  protected toggle(): void {
    if (performance.now() - this.swipedAt < 400) return;
    this.collapsed.update((value) => !value);
  }

  protected down(event: PointerEvent): void {
    if (event.pointerType === 'mouse' && event.button !== 0) return;
    this.start = { id: event.pointerId, y: event.clientY };
  }

  protected move(event: PointerEvent): void {
    if (!this.start || event.pointerId !== this.start.id) return;
    const dy = event.clientY - this.start.y;
    if (!this.dragging() && Math.abs(dy) < 8) return;
    this.dragging.set(true);
    // Offen folgt sie dem Finger nach unten, zu nur ein Stück nach oben
    this.offset.set(this.collapsed() ? Math.max(-24, Math.min(0, dy / 3)) : Math.max(0, dy));
  }

  protected up(event: PointerEvent): void {
    if (!this.start || event.pointerId !== this.start.id) return;
    const dy = event.clientY - this.start.y;
    const wasDragging = this.dragging();
    this.cancel(event);
    if (!wasDragging) return;
    // Ein Ziehen endet nie als Tippen, auch wenn es die Schwelle nicht erreicht
    this.swipedAt = performance.now();
    if (!this.collapsed() && dy >= REST_DRAWER_SWIPE_PX) this.collapsed.set(true);
    else if (this.collapsed() && dy <= -REST_DRAWER_SWIPE_PX) this.collapsed.set(false);
  }

  protected cancel(event: PointerEvent): void {
    if (!this.start || event.pointerId !== this.start.id) return;
    this.start = null;
    this.dragging.set(false);
    this.offset.set(0);
  }
}
