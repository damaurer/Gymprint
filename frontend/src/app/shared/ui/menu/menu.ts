import { CdkMenu, CdkMenuItem, CdkMenuItemCheckbox, CdkMenuTrigger } from '@angular/cdk/menu';
import { Directive } from '@angular/core';

/**
 * Menü auf Basis von CDK Menu (Tastatur, Fokus, Esc, aria-Rollen). Gymprint ergänzt nur die Stile
 * (styles/_overlay.scss). Verwendung:
 *   <button gpButton="icon" [gpMenuTriggerFor]="menu" aria-label="…">…</button>
 *   <ng-template #menu><div gpMenu><button gpMenuItem (triggered)="…">…</button></div></ng-template>
 * Auf dem Smartphone sind längere Aktionslisten ein Sheet (PlanMenue); das Menü ist für kurze Listen
 * und ab Tablet gedacht.
 */
@Directive({
  selector: '[gpMenuTriggerFor]',
  hostDirectives: [{ directive: CdkMenuTrigger, inputs: ['cdkMenuTriggerFor: gpMenuTriggerFor'] }],
})
export class MenuTrigger {}

@Directive({
  selector: '[gpMenu]',
  hostDirectives: [CdkMenu],
  host: { class: 'gp-menu' },
})
export class Menu {}

@Directive({
  selector: '[gpMenuItem]',
  hostDirectives: [{ directive: CdkMenuItem, outputs: ['cdkMenuItemTriggered: triggered'] }],
  host: { class: 'gp-menu-item' },
})
export class MenuItem {}

/** Schalter im Menü (`menuitemcheckbox`, z. B. „Antworten vorlesen“, #114); `checked` setzt `aria-checked`. */
@Directive({
  selector: '[gpMenuItemCheckbox]',
  hostDirectives: [
    {
      directive: CdkMenuItemCheckbox,
      inputs: ['cdkMenuItemChecked: checked'],
      outputs: ['cdkMenuItemTriggered: triggered'],
    },
  ],
  host: { class: 'gp-menu-item' },
})
export class MenuItemCheckbox {}
