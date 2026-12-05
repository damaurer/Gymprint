import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface EndSheetData {
  readonly startedAt: string;
  readonly endedAt: string;
  /** Ende des letzten Satzes als Vorschlag (vergessenes Ende, FA-RES-01). */
  readonly lastSetEnd: string | null;
  readonly now: Date;
}

/** Ortszeit für `<input type="datetime-local">` („2026-11-27T18:42“). */
export function toLocalInput(iso: string): string {
  const date = new Date(iso);
  const pad = (value: number) => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/**
 * „Ende korrigieren“ in der Historie (#75, FA-HIST-03): neues Ende als Datum und Uhrzeit, wahlweise das Ende des
 * letzten Satzes. Liefert das Ende als ISO 8601; es liegt nach dem Start und nicht in der Zukunft.
 */
@Component({
  selector: 'gp-history-end-sheet',
  imports: [Button, Chip, Field, Input, TranslatePipe],
  template: `
    <h2 class="title">{{ 'history.end.title' | translate }}</h2>
    @if (data.lastSetEnd; as last) {
      <div>
        <button gpChip type="button" data-testid="end-last-set" (click)="value.set(local(last))">
          {{ 'history.end.lastSet' | translate: { time: format.date(last, 'time') } }}
        </button>
      </div>
    }
    <gp-field
      [label]="'history.end.label' | translate"
      [error]="valid() ? null : ('history.end.invalid' | translate)"
    >
      <input
        gpInput
        type="datetime-local"
        data-testid="end-input"
        [min]="local(data.startedAt)"
        [max]="local(data.now.toISOString())"
        [value]="value()"
        (input)="value.set($any($event.target).value)"
      />
    </gp-field>
    <button gpButton type="button" data-testid="end-save" [disabled]="!valid()" (click)="save()">
      {{ 'history.end.save' | translate }}
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class EndSheet {
  protected readonly data = inject<EndSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<string>>(SheetRef);
  protected readonly format = inject(FormatService);
  protected readonly value = signal(toLocalInput(this.data.endedAt));

  private readonly chosen = computed(() => {
    const time = new Date(this.value()).getTime();
    return Number.isFinite(time) ? time : null;
  });
  protected readonly valid = computed(() => {
    const time = this.chosen();
    // Minutengenau: Ende in derselben Minute wie der Start ist erlaubt
    const start = Math.floor(Date.parse(this.data.startedAt) / 60_000) * 60_000;
    return time !== null && time >= start && time <= this.data.now.getTime();
  });

  protected local(iso: string): string {
    return toLocalInput(iso);
  }

  protected save(): void {
    const time = this.chosen();
    if (time === null || !this.valid()) return;
    // Das Feld kennt nur Minuten: Steht dort die Minute des bisherigen Endes bzw. des letzten Satzes, gilt dieser
    // Zeitpunkt sekundengenau (sonst wäre „Speichern“ ohne Änderung eine Korrektur und das Ende läge vor dem Satz).
    for (const exact of [this.data.endedAt, this.data.lastSetEnd]) {
      if (exact && this.value() === toLocalInput(exact)) {
        this.ref.close(
          new Date(Math.max(Date.parse(exact), Date.parse(this.data.startedAt))).toISOString(),
        );
        return;
      }
    }
    // Nicht vor den Start (gleiche Minute)
    const end = Math.max(time, Date.parse(this.data.startedAt));
    this.ref.close(new Date(end).toISOString());
  }
}
