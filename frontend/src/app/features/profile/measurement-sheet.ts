import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { deviceZone } from '../../core/dashboard/dashboard.service';
import { kgToUnit, normalizeKg, unitToKg } from '../../core/format/weight';
import { calendarDay } from '../../core/nutrition/nutrition';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { PROFILE_LIMITS } from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { parse } from './section-sheet';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/**
 * Körperdaten eintragen (#105): Datum (heute vorbelegt, nie in der Zukunft), Gewicht in der gewählten Einheit und
 * Körperfett; je Tag eine Messung, ein vorhandener Tag wird überschrieben oder gelöscht.
 */
@Component({
  selector: 'gp-profile-measurement-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'profile.body.measurementTitle' | translate }}</h2>
      <gp-field [label]="'profile.body.date' | translate">
        <input
          gpInput
          type="date"
          data-testid="profile-measurement-date"
          [max]="today"
          [value]="date()"
          (input)="pick($any($event.target).value)"
        />
      </gp-field>
      <gp-field [label]="'profile.body.weightIn' | translate: { unit: unit() }">
        <input
          gpInput
          type="number"
          inputmode="decimal"
          step="0.1"
          data-testid="profile-measurement-weight"
          [value]="weight()"
          (input)="weight.set($any($event.target).value)"
        />
      </gp-field>
      <gp-field [label]="'profile.body.bodyFatIn' | translate">
        <input
          gpInput
          type="number"
          inputmode="decimal"
          step="0.1"
          data-testid="profile-measurement-fat"
          [min]="limits.bodyFatPct.min"
          [max]="limits.bodyFatPct.max"
          [value]="fat()"
          (input)="fat.set($any($event.target).value)"
        />
      </gp-field>
      @if (invalid()) {
        <p class="error" role="alert">{{ 'profile.sheet.invalid' | translate }}</p>
      }
      <button gpButton type="submit" size="training" data-testid="profile-measurement-save">
        {{ 'profile.sheet.save' | translate }}
      </button>
      @if (existing()) {
        <button gpButton="danger" type="button" (click)="remove()">
          {{ 'profile.body.deleteMeasurement' | translate }}
        </button>
      }
    </form>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-4);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-l);
      color: var(--gp-color-text-strong);
    }
    .error {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ProfileMeasurementSheet {
  private readonly ref = inject<SheetRef<boolean>>(SheetRef);
  private readonly profiles = inject(ProfileService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly unit = inject(PreferencesService).weightUnit;
  protected readonly limits = PROFILE_LIMITS;
  protected readonly today = calendarDay(inject(LOCAL_NOW)(), deviceZone());

  protected readonly date = signal(this.today);
  protected readonly existing = computed(
    () => this.profiles.measurements().find((m) => m.date === this.date()) ?? null,
  );
  protected readonly weight = signal('');
  protected readonly fat = signal('');
  protected readonly invalid = signal(false);

  constructor() {
    this.pick(this.today);
  }

  protected pick(date: string): void {
    if (!date) return;
    this.date.set(date > this.today ? this.today : date);
    const existing = this.profiles.measurements().find((m) => m.date === this.date());
    this.weight.set(
      existing?.weightKg == null ? '' : String(kgToUnit(existing.weightKg, this.unit())),
    );
    this.fat.set(existing?.bodyFatPct == null ? '' : String(existing.bodyFatPct));
  }

  protected async save(): Promise<void> {
    const weight = parse(this.weight(), 0, 9999, true);
    const fat = parse(
      this.fat(),
      PROFILE_LIMITS.bodyFatPct.min,
      PROFILE_LIMITS.bodyFatPct.max,
      true,
    );
    const weightKg = weight == null ? weight : normalizeKg(unitToKg(weight, this.unit()));
    const valid =
      weightKg !== undefined &&
      fat !== undefined &&
      (weightKg === null ||
        (weightKg >= PROFILE_LIMITS.weightKg.min && weightKg <= PROFILE_LIMITS.weightKg.max)) &&
      (weightKg !== null || fat !== null);
    this.invalid.set(!valid);
    if (!valid) return;
    await this.profiles.saveMeasurement(this.date(), {
      weightKg: weightKg ?? null,
      bodyFatPct: fat === null ? null : Math.round(fat * 10) / 10,
    });
    this.toasts.show(this.translate.instant('profile.sheet.saved') as string);
    this.ref.close(true);
  }

  protected async remove(): Promise<void> {
    const existing = this.existing();
    if (!existing) return;
    await this.profiles.removeMeasurement(existing);
    this.toasts.show(this.translate.instant('profile.body.deleted') as string);
    this.ref.close(true);
  }
}
