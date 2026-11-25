import { Injectable, computed, inject, signal } from '@angular/core';

import { ADMIN_PAGES } from './admin-pages';
import { AdminApi, AdminOverview } from './admin-api';

/** Bereiche und Zähler der Administration, einmal je Aufruf geladen (#44). */
@Injectable({ providedIn: 'root' })
export class AdminOverviewStore {
  private readonly api = inject(AdminApi);
  private readonly state = signal<AdminOverview | null>(null);
  readonly failed = signal(false);

  readonly overview = this.state.asReadonly();

  /** Sichtbare Seiten: nur Bereiche, die der Server meldet, mit ihren offenen Punkten. */
  readonly pages = computed(() => {
    const areas = new Map((this.state()?.areas ?? []).map((area) => [area.key, area.openItems]));
    return ADMIN_PAGES.filter((page) => areas.has(page.area)).map((page) => ({
      ...page,
      openItems: areas.get(page.area) ?? 0,
    }));
  });

  async load(): Promise<void> {
    try {
      this.state.set(await this.api.overview());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }
}
