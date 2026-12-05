import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/**
 * Karte (docs/04 §6): Fläche mit großer Rundung, ohne Schatten. Die Karte ist ein Container für
 * Container-Abfragen: `gp-metrics` darin ordnet Kennzahlen nach der Breite der Karte an, nicht nach
 * der Bildschirmbreite (docs/04 §3). `highlight` markiert die Karte mit der einen Aktion (Lichtring).
 */
@Component({
  selector: 'gp-card',
  template: '<ng-content />',
  styleUrl: './card.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '[class.gp-ring]': 'highlight()',
    '[class.gp-glow]': 'highlight()',
  },
})
export class Card {
  readonly highlight = input(false);
}
