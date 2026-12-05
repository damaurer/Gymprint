import { InjectionToken } from '@angular/core';

/**
 * Griff eines offenen Sheets für dessen Inhalt (#258): `inject(SheetRef).close(ergebnis)`. Gleichwertig zu
 * `DialogRef` des CDK, aber ohne dessen Modul: Sheets auf dem Weg zum ersten Seitenaufbau (Rückfrage, Dashboard,
 * Ernährung) ziehen so weder Dialog noch Overlay in die erste Ladewelle. `SheetService` stellt beides bereit.
 */
export abstract class SheetRef<R = unknown> {
  abstract close(result?: R): void;
}

/** Daten des Sheets aus `SheetOptions.data`, wie `DIALOG_DATA`. */
export const SHEET_DATA = new InjectionToken<unknown>('SHEET_DATA');
