import { DestroyRef, Injector, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ShortcutService } from './shortcut.service';

/**
 * Meldet '?' (Übersicht der Tastaturkürzel) für die ganze App an, auch dort, wo der Rahmen fehlt
 * (Training im Vollbild, Willkommensseite). Übersicht und Sheet werden erst beim ersten Aufruf
 * geladen und halten das Startpaket klein. Aufruf im Injektionskontext der Wurzelkomponente.
 */
export function registerHelpShortcut(): void {
  const injector = inject(Injector);
  const translate = inject(TranslateService);
  let open = false;

  const openHelp = async () => {
    if (open) return;
    open = true;
    try {
      const [{ SheetService }, { ShortcutHelp }] = await Promise.all([
        import('../../shared/ui/sheet/sheet.service'),
        import('./shortcut-help'),
      ]);
      await injector.get(SheetService).open<void>(ShortcutHelp, {
        label: translate.instant('shortcuts.title'),
      }).result;
    } finally {
      open = false;
    }
  };

  const unregister = inject(ShortcutService).register({
    title: 'shortcuts.group.global',
    shortcuts: [{ keys: '?', description: 'shortcuts.global.help', run: () => void openHelp() }],
  });
  inject(DestroyRef).onDestroy(unregister);
}
