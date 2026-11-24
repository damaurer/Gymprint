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
  Directive,
  ElementRef,
  Injector,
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
 * aria-describedby.
 */
@Directive({
  selector: '[gpTooltip]',
  host: {
    '[attr.aria-describedby]': 'visible() ? id : null',
    '(mouseenter)': 'show(300)',
    '(mouseleave)': 'hide(100)',
    '(focus)': 'show(0)',
    '(blur)': 'hide(0)',
    '(keydown.escape)': 'hide(0)',
  },
})
export class Tooltip {
  readonly text = input.required<string>({ alias: 'gpTooltip' });

  protected readonly id = `gp-tooltip-${nextId++}`;
  protected readonly visible = signal(false);
  private readonly injector = inject(Injector);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private overlay?: OverlayRef;
  private timer?: ReturnType<typeof setTimeout>;

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      clearTimeout(this.timer);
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
    this.overlay ??= createOverlayRef(this.injector, {
      positionStrategy: createFlexibleConnectedPositionStrategy(this.injector, this.host)
        .withPositions([
          {
            originX: 'center',
            originY: 'top',
            overlayX: 'center',
            overlayY: 'bottom',
            offsetY: -8,
          },
          { originX: 'center', originY: 'bottom', overlayX: 'center', overlayY: 'top', offsetY: 8 },
        ])
        .withViewportMargin(8),
    });
    if (!this.overlay.hasAttached()) {
      const panel = this.overlay.attach(new ComponentPortal(TooltipPanel)).instance;
      panel.text.set(this.text());
      panel.id.set(this.id);
      // Darüberfahren hält den Hinweis offen (WCAG 1.4.13)
      this.overlay.overlayElement.addEventListener('mouseenter', () => clearTimeout(this.timer));
      this.overlay.overlayElement.addEventListener('mouseleave', () => this.hide(100));
    }
    this.visible.set(true);
  }

  private close(): void {
    this.overlay?.detach();
    this.visible.set(false);
  }
}
