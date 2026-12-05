import { ChangeDetectionStrategy, Component, ViewEncapsulation } from '@angular/core';

/**
 * Liste (docs/04 §2, §6): Einträge mit 16 px Abstand und abwechselnder Tönung statt Trennlinien.
 * Auf nativem <ul>/<ol>, damit Screenreader Anzahl und Position ansagen. Die Ansicht als Tabelle
 * ab Stufe L kommt mit der ersten Liste, die sie braucht.
 */
@Component({
  // Attributselektor auf dem nativen Element, damit Rolle, Fokus und Tastatur erhalten bleiben
  // eslint-disable-next-line @angular-eslint/component-selector
  selector: 'ul[gpList], ol[gpList]',
  template: '<ng-content />',
  styles: `
    .gp-list {
      display: grid;
      gap: var(--gp-space-4);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .gp-list > li {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      padding: var(--gp-space-3) var(--gp-space-4);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
    }

    .gp-list > li:nth-child(even) {
      background: var(--gp-color-surface-alt);
    }
  `,
  encapsulation: ViewEncapsulation.None,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { class: 'gp-list', role: 'list' },
})
export class List {}
