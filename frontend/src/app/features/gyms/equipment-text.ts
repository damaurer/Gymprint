import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import type { EquipmentModel, GymEquipment } from '../../core/gyms/equipment';
import { FormatService } from '../../core/format/format.service';

/**
 * Kurztexte der Geräte (#84) wie in den Artboards: „2× · 20–200 kg“, „1 Satz · 2–40 kg · Schritt 2“, in der Suche
 * „2,5–50 kg · 14 Übungen“. Gewichte am Gerät stehen in kg, wie sie am Gerät beschriftet sind (ADR 0057).
 */
@Injectable({ providedIn: 'root' })
export class EquipmentText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  /** Anzahl, Bereich und Schrittweite eines Geräts im Gym. */
  summary(
    item: Pick<GymEquipment, 'quantity' | 'weightKind' | 'weightMin' | 'weightMax' | 'weightStep'>,
  ): string {
    const parts = [
      this.text(item.weightKind === 'set' ? 'gyms.equipment.sets' : 'gyms.equipment.quantity', {
        count: item.quantity,
      }),
    ];
    const range = this.range(item);
    if (range) parts.push(range);
    if (item.weightStep !== null)
      parts.push(this.text('gyms.equipment.step', { step: this.kg(item.weightStep) }));
    return parts.join(' · ');
  }

  /** Bereich und Zahl der Übungen eines Datensatzes (Gerätesuche). */
  model(
    model: Pick<EquipmentModel, 'weightMin' | 'weightMax' | 'exerciseIds' | 'manufacturerText'>,
  ): string {
    const parts: string[] = [];
    if (model.manufacturerText) parts.push(model.manufacturerText);
    const range = this.range(model);
    if (range) parts.push(range);
    parts.push(
      model.exerciseIds.length === 0
        ? this.text('gyms.equipment.exercisesMissing')
        : model.exerciseIds.length === 1
          ? this.text('gyms.equipment.exerciseOne')
          : this.text('gyms.equipment.exercises', { count: model.exerciseIds.length }),
    );
    return parts.join(' · ');
  }

  /** „20–200 kg“, „ab 5 kg“, „bis 40 kg“ oder leer. */
  range(item: { weightMin: number | null; weightMax: number | null }): string {
    if (item.weightMin !== null && item.weightMax !== null)
      return this.text('gyms.equipment.range', {
        min: this.kg(item.weightMin),
        max: this.kg(item.weightMax),
      });
    if (item.weightMin !== null)
      return this.text('gyms.equipment.rangeFrom', { min: this.kg(item.weightMin) });
    if (item.weightMax !== null)
      return this.text('gyms.equipment.rangeTo', { max: this.kg(item.weightMax) });
    return '';
  }

  /** Gewicht in kg mit bis zu zwei Nachkommastellen (1,25-kg-Scheiben). */
  kg(value: number): string {
    return this.format.number(value, 2);
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
