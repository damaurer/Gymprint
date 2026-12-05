import { DestroyRef, Injector, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ShortcutService } from './shortcut.service';

let open = false;

/**
 * Öffnet die Übersicht der Tastaturkürzel als Sheet, höchstens einmal gleichzeitig. Übersicht und Sheet
 * werden erst beim ersten Aufruf geladen und halten das Startpaket klein.
 */
export async function openShortcutHelp(injector: Injector): Promise<void> {
  if (open) return;
  open = true;
  try {
    const [{ SheetService }, { ShortcutHelp }] = await Promise.all([
      import('../../shared/ui/sheet/sheet.service'),
      import('./shortcut-help'),
    ]);
    await injector.get(SheetService).open<void>(ShortcutHelp, {
      label: injector.get(TranslateService).instant('shortcuts.title'),
    }).result;
  } finally {
    open = false;
  }
}

/**
 * Meldet '?' (Übersicht der Tastaturkürzel) für die ganze App an, auch dort, wo der Rahmen fehlt
 * (Training im Vollbild, Willkommensseite). Aufruf im Injektionskontext der Wurzelkomponente. Ohne
 * Einzeltasten-Kürzel ist die Übersicht über die Einstellungen erreichbar.
 */
export function registerHelpShortcut(): void {
  const injector = inject(Injector);
  const unregister = inject(ShortcutService).register('global', {
    help: () => void openShortcutHelp(injector),
  });
  inject(DestroyRef).onDestroy(unregister);
}
