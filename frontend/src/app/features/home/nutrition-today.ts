import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { progress, totals } from '../../core/nutrition/nutrition';
import { NutritionService } from '../../core/nutrition/nutrition.service';

/**
 * Kompakte Ernährungsübersicht des Tages im Dashboard (#93, docs/04 §5.3, nur Desktop): verbleibende Kalorien, Gegessen
 * gegen Ziel und Wasser, mit Weg zur Ernährung. Aus der lokalen Kopie, also auch offline.
 */
@Component({
  selector: 'gp-nutrition-today',
  imports: [RouterLink, TranslatePipe],
  template: `
    <section class="nutrition" aria-labelledby="home-nutrition-title" data-testid="home-nutrition">
      <div class="section-head">
        <h3 class="label" id="home-nutrition-title">{{ 'home.nutrition.title' | translate }}</h3>
        <a routerLink="/nutrition">{{ 'home.nutrition.open' | translate }}</a>
      </div>
      <p class="value gp-num">
        <span class="big" data-testid="home-nutrition-remaining">{{
          format.number(remaining())
        }}</span>
        <span class="unit">{{
          (remaining() >= 0 ? 'home.nutrition.remaining' : 'home.nutrition.over') | translate
        }}</span>
      </p>
      <div
        class="bar"
        role="progressbar"
        aria-valuemin="0"
        aria-valuemax="100"
        [attr.aria-label]="'home.nutrition.kcalLabel' | translate"
        [attr.aria-valuenow]="kcalPercent()"
      >
        <span class="fill" [style.width.%]="kcalPercent()"></span>
      </div>
      <p class="meta gp-num">
        {{
          'home.nutrition.eaten'
            | translate: { eaten: format.number(eaten()), goal: format.kcal(goals().kcal) }
        }}
        ·
        {{
          'home.nutrition.water'
            | translate: { water: format.water(water()), goal: format.water(goals().waterMl) }
        }}
      </p>
    </section>
  `,
  styles: `
    .nutrition {
      display: grid;
      gap: var(--gp-space-2);
    }
    .section-head {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }
    .label {
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
    .value {
      display: flex;
      align-items: baseline;
      gap: var(--gp-space-2);
      margin: 0;
    }
    .big {
      font: var(--gp-text-metric-m);
      color: var(--gp-color-text-strong);
    }
    .unit,
    .meta {
      margin: 0;
      font: var(--gp-text-body-s);
      color: var(--gp-color-text-secondary);
    }
    .bar {
      height: 6px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-chart-muted);
      overflow: hidden;
    }
    .fill {
      display: block;
      height: 100%;
      border-radius: var(--gp-radius-full);
      background: var(--gp-chart-1);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class NutritionToday {
  private readonly nutrition = inject(NutritionService);
  protected readonly format = inject(FormatService);

  /** Heute; jede Minute neu bestimmt, damit die Übersicht nach Mitternacht den neuen Tag zeigt. */
  private readonly today = signal(this.nutrition.today());
  protected readonly goals = computed(() => this.nutrition.goals());
  protected readonly eaten = computed(() => {
    this.nutrition.entries();
    return totals(this.nutrition.entriesOn(this.today())).kcal;
  });
  protected readonly water = computed(() => {
    this.nutrition.days();
    return this.nutrition.dayOn(this.today())?.waterMl ?? 0;
  });
  protected readonly remaining = computed(() => this.goals().kcal - this.eaten());
  protected readonly kcalPercent = computed(() =>
    Math.round(progress(this.eaten(), this.goals().kcal) * 100),
  );

  constructor() {
    const timer = setInterval(() => this.today.set(this.nutrition.today()), 60_000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }
}
