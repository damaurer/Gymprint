import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import type { Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { List } from '../../shared/ui/list/list';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface SourceSheetData {
  /** Das neue Gym; es steht nicht zur Wahl. */
  readonly excludeId: string;
}

/**
 * Quelle für „Als Kopie eines anderen Gyms starten“ (#82, FA-GYM-07): erst die Standorte des eigenen Anbieters, dann
 * die übrigen gespiegelten Gyms; die Suche findet online alle. Das Übernehmen der Geräte als „ungeprüft“ folgt mit
 * den Geräten (#84).
 */
@Component({
  selector: 'gp-gym-source-sheet',
  imports: [Button, Field, Input, List, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.copy.title' | translate }}</h2>
    <gp-field [label]="'gyms.search.label' | translate">
      <input
        gpInput
        type="search"
        autocomplete="off"
        [value]="query()"
        (input)="search($any($event.target).value)"
      />
    </gp-field>
    @for (group of groups(); track group.key) {
      <h3 class="label" [id]="'gym-source-' + group.key">{{ group.title }}</h3>
      <ul gpList [attr.aria-labelledby]="'gym-source-' + group.key">
        @for (gym of group.gyms; track gym.id) {
          <li>
            <span class="text">
              <span class="name">{{ gym.name }}</span>
              <span class="sub">{{ sub(gym) }}</span>
            </span>
            <button gpButton="secondary" type="button" (click)="ref.close(gym)">
              {{ 'gyms.copy.choose' | translate }}
            </button>
          </li>
        }
      </ul>
    } @empty {
      <p class="empty">{{ 'gyms.copy.empty' | translate }}</p>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .text {
      display: grid;
      flex: 1;
    }

    .sub,
    .empty {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SourceSheet {
  protected readonly ref = inject<SheetRef<Gym>>(SheetRef);
  private readonly data = inject<SourceSheetData>(SHEET_DATA);
  private readonly store = inject(GymStore);
  private readonly translate = inject(TranslateService);

  protected readonly query = signal('');
  private readonly found = signal<readonly Gym[] | null>(null);
  private request = 0;

  protected readonly groups = computed(() => {
    const provider = this.store.providerId();
    const all = (this.found() ?? this.store.gyms()).filter(
      (gym) =>
        gym.id !== this.data.excludeId && gym.status === 'active' && gym.version !== undefined,
    );
    const own = provider ? all.filter((gym) => gym.providerId === provider) : [];
    const others = all.filter((gym) => !own.includes(gym));
    const groups: { key: string; title: string; gyms: readonly Gym[] }[] = [];
    if (own.length > 0)
      groups.push({
        key: 'provider',
        title: this.text('gyms.copy.provider', { provider: own[0].providerName }),
        gyms: own,
      });
    if (others.length > 0)
      groups.push({
        key: 'others',
        title: this.text(this.found() ? 'gyms.copy.results' : 'gyms.copy.mine'),
        gyms: others,
      });
    return groups;
  });

  protected async search(query: string): Promise<void> {
    this.query.set(query);
    const request = ++this.request;
    if (query.trim().length < 2) {
      this.found.set(null);
      return;
    }
    try {
      const result = await this.store.search(query);
      if (request === this.request) this.found.set(result.hits.map((hit) => hit.gym));
    } catch {
      if (request === this.request) this.found.set(null);
    }
  }

  protected sub(gym: Gym): string {
    return [gym.providerName ?? this.text('gyms.independent'), gym.city]
      .filter(Boolean)
      .join(' · ');
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
