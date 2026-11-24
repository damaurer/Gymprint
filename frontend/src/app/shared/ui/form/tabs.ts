import {
  ChangeDetectionStrategy,
  Component,
  Directive,
  ElementRef,
  computed,
  inject,
  input,
  model,
} from '@angular/core';

let nextId = 0;

export interface TabOption {
  readonly id: string;
  /** Übersetzter Text. */
  readonly label: string;
}

/**
 * Reiter (WAI-ARIA Tabs): Pfeiltasten, Pos1 und Ende wechseln und aktivieren den Reiter; nur der
 * aktive Reiter steht in der Tab-Reihenfolge. Inhalte stehen in Elementen mit gpTabPanel="id".
 */
@Component({
  selector: 'gp-tabs',
  template: `
    <div class="list" role="tablist" [attr.aria-label]="label()">
      @for (tab of tabs(); track tab.id) {
        <button
          type="button"
          (keydown)="onKeydown($event)"
          role="tab"
          class="tab"
          [id]="tabId(tab.id)"
          [attr.aria-selected]="tab.id === active()"
          [attr.aria-controls]="panelId(tab.id)"
          [tabIndex]="tab.id === active() ? 0 : -1"
          (click)="selected.set(tab.id)"
        >
          {{ tab.label }}
        </button>
      }
    </div>
    <ng-content />
  `,
  styleUrl: './tabs.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Tabs {
  readonly label = input.required<string>();
  readonly tabs = input.required<readonly TabOption[]>();
  readonly selected = model<string>();

  readonly active = computed(() => this.selected() ?? this.tabs()[0]?.id);
  private readonly prefix = `gp-tabs-${nextId++}`;
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  tabId(id: string): string {
    return `${this.prefix}-${id}-tab`;
  }

  panelId(id: string): string {
    return `${this.prefix}-${id}-panel`;
  }

  protected onKeydown(event: KeyboardEvent): void {
    const tabs = this.tabs();
    const current = tabs.findIndex((tab) => tab.id === this.active());
    const moves: Record<string, number> = {
      ArrowRight: current + 1,
      ArrowLeft: current - 1,
      Home: 0,
      End: tabs.length - 1,
    };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const next = (moves[event.key] + tabs.length) % tabs.length;
    this.selected.set(tabs[next].id);
    queueMicrotask(() =>
      this.host.nativeElement.querySelectorAll<HTMLElement>('[role="tab"]')[next]?.focus(),
    );
  }
}

/** Inhalt eines Reiters; nur der aktive ist sichtbar. */
@Directive({
  selector: '[gpTabPanel]',
  host: {
    role: 'tabpanel',
    tabindex: '0',
    '[id]': 'tabs.panelId(id())',
    '[attr.aria-labelledby]': 'tabs.tabId(id())',
    '[hidden]': 'tabs.active() !== id()',
  },
})
export class TabPanel {
  readonly id = input.required<string>({ alias: 'gpTabPanel' });
  protected readonly tabs = inject(Tabs);
}
