import { ChangeDetectionStrategy, Component } from '@angular/core';

/**
 * Schwebende Aktionsleiste (docs/04 §4.1, §4.2): auf dem Smartphone pillenförmig und glasartig
 * 20 px über der Navigation, ab Stufe L als Schaltflächen am unteren Ende des Bereichs.
 */
@Component({
  selector: 'gp-action-bar',
  template: '<ng-content />',
  styleUrl: './action-bar.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'group' },
})
export class ActionBar {}
