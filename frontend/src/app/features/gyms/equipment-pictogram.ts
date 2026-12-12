import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { equipmentPictogram } from '../../core/gyms/equipment-pictogram';
import { Icon } from '../../shared/icon/icon';

/**
 * Bild eines Geräts (Geräteliste, Tabelle, Gerät bearbeiten, Foto-Ergebnis): Symbol des Gerätetyps auf getönter
 * Fläche (`equipmentPictogram`). Rein dekorativ, der Name steht daneben.
 */
@Component({
  selector: 'gp-equipment-pictogram',
  imports: [Icon],
  template: `<gp-icon [name]="name()" />`,
  styles: `
    :host {
      display: inline-grid;
      flex: none;
      place-items: center;
      width: var(--gp-pictogram-size, 44px);
      height: var(--gp-pictogram-size, 44px);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-action-tint);
      color: var(--gp-color-action-text);
      --gp-icon-size: calc(var(--gp-pictogram-size, 44px) * 0.6);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { 'aria-hidden': 'true', '[attr.data-pictogram]': 'name()' },
})
export class EquipmentPictogramTile {
  readonly typeId = input.required<string>();
  readonly deviceTypeId = input<string | null | undefined>(null);

  protected readonly name = computed(() =>
    equipmentPictogram({ typeId: this.typeId(), deviceTypeId: this.deviceTypeId() }),
  );
}
