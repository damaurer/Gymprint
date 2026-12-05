import { DestroyRef, Directive, TemplateRef, inject } from '@angular/core';

import { ShellStateService } from './shell-state.service';

/**
 * Legt die eine Aktion rechts in der Kopfzeile fest, solange die Seite angezeigt wird:
 *   <button *gpHeaderAction gpButton="icon" aria-label="…"><gp-icon name="search" /></button>
 */
@Directive({ selector: '[gpHeaderAction]' })
export class HeaderAction {
  constructor() {
    const state = inject(ShellStateService);
    const template = inject(TemplateRef);
    state.headerAction.set(template);
    // Beim Verlassen der Seite nur entfernen, wenn keine neue Seite schon ihre Aktion gesetzt hat.
    inject(DestroyRef).onDestroy(() => {
      if (state.headerAction() === template) state.headerAction.set(null);
    });
  }
}
