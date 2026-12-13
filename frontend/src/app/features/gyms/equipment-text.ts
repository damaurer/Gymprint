import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import type { EquipmentModel, GymEquipment } from '../../core/gyms/equipment';
import { isUnchecked, reportState } from '../../core/gyms/equipment-upkeep';
import { FormatService } from '../../core/format/format.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';

/**
 * Kurztexte der Geräte (#84) wie in den Artboards: „2× · 20–200 kg“, „1 Satz · 2–40 kg · Schritt 2“, in der Suche
 * „2,5–50 kg · 14 Übungen“. Gewichte am Gerät stehen in kg, wie sie am Gerät beschriftet sind (ADR 0057).
 */
@Injectable({ providedIn: 'root' })
export class EquipmentText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly now = inject(LOCAL_NOW);

  /** „Ungeprüft“: nie bestätigt oder seit über 90 Tagen nicht (FA-GYM-12, #87). */
  unchecked(item: GymEquipment): boolean {
    return isUnchecked(item, this.now());
  }

  /**
   * Stand der Meldung (#87): „Deine Meldung gilt für dich sofort“, „Gemeldet: defekt · wirksam für alle ab Do 14:00“
   * oder „defekt“; bei „nicht mehr da“ die Stimmen zum Entfernen (ADR 0119); `null` ohne Meldung.
   */
  report(item: GymEquipment): string | null {
    const state = reportState(item);
    if (!state) return null;
    if (state.kind === 'effective') return this.text('gyms.edit.effective.' + state.status);
    if (state.status === 'removed') {
      // Stimmen zum Entfernen laufen nicht ab (ADR 0119)
      const params = { votes: item.removalVotes ?? 0, needed: item.removalVotesNeeded ?? 2 };
      return this.text(
        state.kind === 'own' ? 'gyms.edit.ownRemovalVote' : 'gyms.edit.pendingRemoval',
        params,
      );
    }
    const date = state.effectiveAt ? this.when(state.effectiveAt) : null;
    if (state.kind === 'own')
      return date
        ? this.text('gyms.edit.ownReportUntil', { date })
        : this.text('gyms.edit.ownReport');
    return date ? this.text('gyms.edit.pending.' + state.status, { date }) : null;
  }

  /** „Do. 14:00“. */
  private when(iso: string): string {
    return `${this.format.date(iso, 'weekday')} ${this.format.date(iso, 'time')}`;
  }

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
