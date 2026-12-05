import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Field, Input } from '../../shared/ui/form/field';
import { AdminApi, type AdminGym } from './admin-api';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Länge eines Ausschlusses; `permanent` = bis zur Aufhebung. */
export const BAN_DURATIONS = ['7', '30', '90', 'permanent'] as const;
export type BanDuration = (typeof BAN_DURATIONS)[number];

/** Wie auf dem Server (`GymModeration.MAX_REASON`). */
export const BAN_REASON_MAX = 500;

const DAY_MS = 24 * 60 * 60 * 1000;

export interface BanSheetData {
  readonly pseudonym: string;
}

export interface BanSheetResult {
  readonly reason: string;
  /** ISO-Zeitpunkt oder `null` für dauerhaft. */
  readonly until: string | null;
}

/** Ende eines Ausschlusses ab jetzt. */
export function banUntil(duration: BanDuration, now = Date.now()): string | null {
  return duration === 'permanent' ? null : new Date(now + Number(duration) * DAY_MS).toISOString();
}

/**
 * Person von der Mitwirkung an Gym-Daten ausschließen (#90, FA-GYM-20): nur über das Pseudonym, mit Grund und Dauer.
 */
@Component({
  selector: 'gp-ban-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <form class="sheet" (submit)="$event.preventDefault(); save()">
      <h2 class="title">{{ 'admin.moderation.ban.title' | translate }}</h2>
      <p class="hint">
        {{ 'admin.moderation.ban.hint' | translate: { pseudonym: data.pseudonym } }}
      </p>
      <gp-field
        [label]="'admin.moderation.ban.reason' | translate"
        [required]="true"
        [error]="
          showError() && !reason().trim()
            ? ('admin.moderation.ban.reasonMissing' | translate)
            : null
        "
      >
        <textarea
          gpInput
          rows="3"
          data-testid="ban-reason"
          [attr.maxlength]="reasonMax"
          [value]="reason()"
          (input)="reason.set($any($event.target).value)"
        ></textarea>
      </gp-field>
      <gp-field [label]="'admin.moderation.ban.duration' | translate">
        <select gpInput (change)="duration.set($any($event.target).value)">
          @for (option of durations; track option) {
            <option [value]="option" [selected]="duration() === option">
              {{ 'admin.moderation.ban.durations.' + option | translate }}
            </option>
          }
        </select>
      </gp-field>
      <div class="buttons">
        <button gpButton="danger" type="submit">
          {{ 'admin.moderation.ban.save' | translate }}
        </button>
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </form>
  `,
  styleUrl: './admin-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BanSheet {
  protected readonly ref = inject<SheetRef<BanSheetResult>>(SheetRef);
  protected readonly data = inject<BanSheetData>(SHEET_DATA);
  protected readonly durations = BAN_DURATIONS;
  protected readonly reasonMax = BAN_REASON_MAX;
  protected readonly reason = signal('');
  protected readonly duration = signal<BanDuration>('30');
  protected readonly showError = signal(false);

  protected save(): void {
    const reason = this.reason().trim();
    if (!reason) {
      this.showError.set(true);
      return;
    }
    this.ref.close({ reason, until: banUntil(this.duration()) });
  }
}

export interface GymPickData {
  /** Das Gym, das im Ziel aufgeht. */
  readonly source: { readonly id: string; readonly name: string };
}

/**
 * Ziel einer Gym-Zusammenführung wählen (#90, FA-ADM-08): Suche über `GET /api/admin/gyms`, nur aktive Gyms ohne die
 * Quelle. Schließt mit dem gewählten Gym.
 */
@Component({
  selector: 'gp-gym-pick-sheet',
  imports: [Button, Field, Input, TranslatePipe],
  template: `
    <div class="sheet">
      <h2 class="title">{{ 'admin.moderation.merge.title' | translate }}</h2>
      <p class="hint">
        {{ 'admin.moderation.merge.hint' | translate: { name: data.source.name } }}
      </p>
      <gp-field [label]="'admin.moderation.merge.search' | translate">
        <input
          gpInput
          type="search"
          autocomplete="off"
          data-testid="gym-merge-search"
          [value]="query()"
          (input)="search($any($event.target).value)"
        />
      </gp-field>
      <ul class="results" role="list">
        @for (gym of results(); track gym.id) {
          <li class="result">
            <span class="name">
              {{ gym.name }}
              @if (gym.city) {
                <span class="muted">· {{ gym.city }}</span>
              }
            </span>
            <button gpButton="secondary" type="button" (click)="ref.close(gym)">
              {{ 'admin.moderation.merge.choose' | translate }}
            </button>
          </li>
        } @empty {
          @if (searched()) {
            <li class="hint">{{ 'admin.moderation.merge.none' | translate }}</li>
          }
        }
      </ul>
      <div class="buttons">
        <button gpButton="secondary" type="button" (click)="ref.close()">
          {{ 'admin.moderation.cancel' | translate }}
        </button>
      </div>
    </div>
  `,
  styleUrl: './admin-sheet.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymPickSheet {
  protected readonly ref = inject<SheetRef<AdminGym>>(SheetRef);
  protected readonly data = inject<GymPickData>(SHEET_DATA);
  private readonly api = inject(AdminApi);

  protected readonly query = signal('');
  protected readonly searched = signal(false);
  private readonly hits = signal<AdminGym[]>([]);
  protected readonly results = computed(() =>
    this.hits().filter((gym) => gym.id !== this.data.source.id && gym.status === 'active'),
  );
  private request = 0;

  protected async search(query: string): Promise<void> {
    this.query.set(query);
    const request = ++this.request;
    if (!query.trim()) {
      this.hits.set([]);
      this.searched.set(false);
      return;
    }
    const page = await this.api.searchGyms(query.trim()).catch(() => ({ items: [] }));
    if (request !== this.request) return;
    this.hits.set(page.items);
    this.searched.set(true);
  }
}
