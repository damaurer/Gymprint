import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';

import { BackStackService } from '../../core/navigation/back-stack.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import type { EquipmentAddData, EquipmentAddResult } from './equipment-add-sheet';

/**
 * Öffnet „Gerät hinzufügen“ für ein Gym und führt „als neues Gerät erfassen“ weiter zu `GeraetNeu`
 * (`returnTo: 'setup'` führt danach zurück zur Geräteliste beim Einrichten).
 */
@Injectable({ providedIn: 'root' })
export class EquipmentAdder {
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);

  async add(gymId: string, areas: readonly string[], returnTo?: 'setup'): Promise<void> {
    // Das Sheet erst beim Öffnen laden (#280): Gym-Seite und Einrichten brauchen es nicht für das erste Bild
    const { EquipmentAddSheet } = await import('./equipment-add-sheet');
    const result = await this.sheets.open<EquipmentAddResult, EquipmentAddData>(EquipmentAddSheet, {
      label: this.translate.instant('gyms.add.title') as string,
      data: { gymId, areas },
    }).result;
    if (result?.kind !== 'new') return;
    const queryParams: Record<string, string> = {};
    if (result.name) queryParams['name'] = result.name;
    if (returnTo) queryParams['return'] = returnTo;
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', gymId, 'equipment', 'new'], { queryParams });
  }
}
