import { HttpClient } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, OnInit, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { Card } from '../../shared/ui/card/card';
import { Metric, Metrics } from '../../shared/ui/card/metrics';

/** Kennzahlen aus `GET /api/settings/statistics` (FA-SET-08). */
export interface SettingsStatistics {
  readonly workouts: number;
  readonly plans: number;
  readonly exercises: number;
}

const CACHE_KEY = 'settings.statistics';
/** Offline gilt der letzte bekannte Stand bis zu 30 Tage. */
const CACHE_TTL_MS = 30 * 24 * 60 * 60_000;

/**
 * Statistik in den Einstellungen (FA-SET-08): Einheiten, Pläne und eigene Übungen über die Zählung der
 * Module auf dem Server. Offline zeigt sie den zuletzt geladenen Stand, ohne einen Stand „–“.
 */
@Component({
  selector: 'gp-statistics-settings',
  imports: [Card, Metric, Metrics, TranslatePipe],
  template: `
    <gp-card>
      <gp-metrics data-testid="settings-statistics">
        <gp-metric
          [label]="'settings.statistics.workouts' | translate"
          [value]="show(stats()?.workouts)"
        />
        <gp-metric
          [label]="'settings.statistics.plans' | translate"
          [value]="show(stats()?.plans)"
        />
        <gp-metric
          [label]="'settings.statistics.exercises' | translate"
          [value]="show(stats()?.exercises)"
        />
      </gp-metrics>
    </gp-card>
  `,
  styles: `
    /* Drei Kennzahlen nebeneinander wie im Artboard, auch auf dem Smartphone */
    gp-metrics {
      grid-auto-flow: column;
      grid-auto-columns: 1fr;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatisticsSettings implements OnInit {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly format = inject(FormatService);
  protected readonly stats = signal<SettingsStatistics | null>(null);

  ngOnInit(): void {
    void this.load();
  }

  protected show(value: number | undefined): string {
    return value === undefined ? '–' : this.format.number(value);
  }

  private async load(): Promise<void> {
    // Lokaler Stand und Server parallel: Die Datenbank öffnet sich erst nach der Anmeldung.
    void this.store
      .cached<SettingsStatistics>(CACHE_KEY)
      .then((cached) => {
        if (cached && this.stats() === null) this.stats.set(cached);
      })
      .catch(() => undefined);
    try {
      const fresh = await firstValueFrom(
        this.http.get<SettingsStatistics>('/api/settings/statistics'),
      );
      this.stats.set(fresh);
      void this.store.cache(CACHE_KEY, fresh, CACHE_TTL_MS).catch(() => undefined);
    } catch {
      // Offline oder Server nicht erreichbar: letzter Stand bleibt stehen.
    }
  }
}
