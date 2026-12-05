import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { type GeoAddress, streetAddress } from '../../core/gyms/geocoding.service';
import { type Gym, isHomegym } from '../../core/gyms/gym';
import { GymHistoryStore } from '../../core/gyms/gym-history.service';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { AddressField } from './address-field';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Antwort des Sheets: geändert oder nicht. */
export type GymMasterResult = 'saved' | 'unchanged';

/**
 * Stammdaten eines Gyms ändern (#88, FA-GYM-14): Name, Adresse, Postleitzahl und Ort; jede Änderung steht im Verlauf
 * und kann von anderen zurückgenommen werden. Geht offline (Warteschlange). Das Land ändert nur die Moderation; den
 * Anbieter nimmt der Server an (`MASTER_FIELDS`), das Sheet bietet ihn nicht an. Bei Homegyms (#89) nur der Name.
 */
@Component({
  selector: 'gp-gym-master-sheet',
  imports: [AddressField, Button, Field, Input, TranslatePipe],
  template: `
    <form class="form" novalidate (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'gyms.master.title' | translate }}</h2>
      <p class="hint">
        {{ (home ? 'gyms.master.homeHint' : 'gyms.master.hint') | translate }}
      </p>
      <gp-field [label]="'gyms.new.name' | translate" [required]="true" [error]="nameError()">
        <input
          gpInput
          type="text"
          autocomplete="off"
          maxlength="200"
          data-testid="gym-master-name"
          [value]="name()"
          (input)="name.set($any($event.target).value)"
        />
      </gp-field>
      @if (!home) {
        <gp-address-field
          [label]="'gyms.new.address' | translate"
          [value]="address()"
          (valueChange)="address.set($event)"
          (picked)="pick($event)"
        />
        <gp-field [label]="'gyms.new.postalCode' | translate">
          <input
            gpInput
            type="text"
            inputmode="numeric"
            autocomplete="postal-code"
            maxlength="20"
            [value]="postalCode()"
            (input)="postalCode.set($any($event.target).value)"
          />
        </gp-field>
        <gp-field [label]="'gyms.new.city' | translate" [required]="true" [error]="cityError()">
          <input
            gpInput
            type="text"
            autocomplete="address-level2"
            maxlength="120"
            data-testid="gym-master-city"
            [value]="city()"
            (input)="city.set($any($event.target).value)"
          />
        </gp-field>
      }
      <div class="actions">
        <button gpButton="primary" type="submit" data-testid="gym-master-save">
          {{ 'gyms.master.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close('unchanged')">
          {{ 'gyms.master.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styles: `
    .form {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymMasterSheet {
  protected readonly ref = inject<SheetRef<GymMasterResult>>(SheetRef);
  private readonly gym = inject<Gym>(SHEET_DATA);
  private readonly history = inject(GymHistoryStore);
  private readonly translate = inject(TranslateService);
  /** Homegym: ohne Adresse und Ort. */
  protected readonly home = isHomegym(this.gym);

  protected readonly name = signal(this.gym.name);
  protected readonly address = signal(this.gym.address ?? '');
  protected readonly postalCode = signal(this.gym.postalCode ?? '');
  protected readonly city = signal(this.gym.city ?? '');
  private readonly submitted = signal(false);

  protected readonly nameError = computed(() =>
    this.submitted() && this.name().trim() === '' ? this.text('gyms.new.nameRequired') : null,
  );
  protected readonly cityError = computed(() =>
    this.submitted() && !this.home && this.city().trim() === ''
      ? this.text('gyms.new.cityRequired')
      : null,
  );

  protected pick(suggestion: GeoAddress): void {
    const street = streetAddress(suggestion);
    if (street) this.address.set(street);
    if (suggestion.postalCode) this.postalCode.set(suggestion.postalCode);
    if (suggestion.city) this.city.set(suggestion.city);
  }

  protected async save(): Promise<void> {
    this.submitted.set(true);
    if (this.nameError() || this.cityError()) return;
    const saved = await this.history.updateMasterData(
      this.gym,
      this.home
        ? { name: this.name() }
        : {
            name: this.name(),
            address: this.address(),
            postalCode: this.postalCode(),
            city: this.city(),
          },
    );
    this.ref.close(saved ? 'saved' : 'unchanged');
  }

  private text(key: string): string {
    return this.translate.instant(key) as string;
  }
}
