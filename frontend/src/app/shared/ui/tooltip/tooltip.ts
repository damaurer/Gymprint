import { ComponentPortal } from '@angular/cdk/portal';
import {
  OverlayRef,
  createFlexibleConnectedPositionStrategy,
  createOverlayRef,
} from '@angular/cdk/overlay';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  DOCUMENT,
  Directive,
  ElementRef,
  Injector,
  effect,
  inject,
  input,
  signal,
} from '@angular/core';

let nextId = 0;

@Component({
  selector: 'gp-tooltip',
  template: '{{ text() }}',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'tooltip', class: 'gp-tooltip', '[id]': 'id()' },
})
export class TooltipPanel {
  readonly text = signal('');
  readonly id = signal('');
}

/**
 * Ergänzender Hinweis bei Zeiger und Fokus (nie die einzige Information). Nach WCAG 1.4.13:
 * erscheint verzögert, bleibt beim Darüberfahren stehen und schließt mit Esc. Verknüpft per
 * aria-describedby. Esc wirkt auch, wenn der Hinweis nur per Maus offen ist und der Fokus woanders liegt.
 */
@Directive({
  selector: '[gpTooltip]',
  host: {
    '[attr.aria-describedby]': 'visible() ? id : null',
    '(mouseenter)': 'show(300)',
    '(mouseleave)': 'hide(100)',
    '(focus)': 'show(0)',
    '(blur)': 'hide(0)',
  },
})
export class Tooltip {
  readonly text = input.required<string>({ alias: 'gpTooltip' });

  protected readonly id = `gp-tooltip-${nextId++}`;
  protected readonly visible = signal(false);
  private readonly injector = inject(Injector);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly document = inject(DOCUMENT);
  private overlay?: OverlayRef;
  private panel?: TooltipPanel;
  private timer?: ReturnType<typeof setTimeout>;
  /** Esc schließt zuerst nur den Hinweis, nicht zugleich ein Sheet darunter. */
  private readonly onEscape = (event: KeyboardEvent) => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    this.hide(0);
  };

  constructor() {
    // Ändert sich der Text, während der Hinweis offen ist, zieht er nach.
    effect(() => this.panel?.text.set(this.text()));
    inject(DestroyRef).onDestroy(() => {
      clearTimeout(this.timer);
      this.document.removeEventListener('keydown', this.onEscape, true);
      this.overlay?.dispose();
    });
  }

  show(delay: number): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.open(), delay);
  }

  hide(delay: number): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.close(), delay);
  }

  private open(): void {
    if (!this.overlay) {
      this.overlay = createOverlayRef(this.injector, {
        positionStrategy: createFlexibleConnectedPositionStrategy(this.injector, this.host)
          .withPositions([
            {
              originX: 'center',
              originY: 'top',
              overlayX: 'center',
              overlayY: 'bottom',
              offsetY: -8,
            },
            {
              originX: 'center',
              originY: 'bottom',
              overlayX: 'center',
              overlayY: 'top',
              offsetY: 8,
            },
          ])
          .withViewportMargin(8),
      });
      // Darüberfahren hält den Hinweis offen (WCAG 1.4.13); einmal je Overlay anmelden
      this.overlay.overlayElement.addEventListener('mouseenter', () => clearTimeout(this.timer));
      this.overlay.overlayElement.addEventListener('mouseleave', () => this.hide(100));
    }
    if (!this.overlay.hasAttached()) {
      this.panel = this.overlay.attach(new ComponentPortal(TooltipPanel)).instance;
      this.panel.text.set(this.text());
      this.panel.id.set(this.id);
      this.document.addEventListener('keydown', this.onEscape, true);
    }
    this.visible.set(true);
  }

  private close(): void {
    this.overlay?.detach();
    this.panel = undefined;
    this.document.removeEventListener('keydown', this.onEscape, true);
    this.visible.set(false);
  }
}
