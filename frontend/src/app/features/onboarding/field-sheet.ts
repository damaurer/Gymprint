import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import {
  ONBOARDING_LIMITS,
  type OnboardingFieldName,
  REQUIRED_FIELDS,
  WEEKDAY_NAMES,
  record,
  strings,
} from '../../core/onboarding/onboarding';
import {
  AVOIDED_MOVEMENTS,
  type AvoidedMovement,
  BODY_AREAS,
  type BodyArea,
  EXPERIENCE_LEVELS,
  FITNESS_GOALS,
} from '../../core/profile/profile';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { Field, Input } from '../../shared/ui/form/field';
import { type IsoWeekday, Weekdays } from '../../shared/ui/form/weekdays';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface FieldSheetData {
  readonly field: OnboardingFieldName;
  readonly value: unknown;
  /** Gesundheitsangaben dürfen verwendet werden (Einschränkungen nur dann). */
  readonly health: boolean;
}

/** Ergebnis: neuer Wert (wie `fields[].value` des Servers); `null` leert ein optionales Feld. */
export interface FieldSheetResult {
  readonly value: unknown;
}

/**
 * Korrektur eines Felds im Erstgespräch (#112, FA-ONB-08) als Bottom Sheet: das passende Eingabefeld je Angabe
 * (Auswahl als Chips, Zahlen, Wochentage, Ja/Nein, Text). Geprüft wird auf dem Server (`PUT …/fields/{field}`).
 */
@Component({
  selector: 'gp-onboarding-field-sheet',
  imports: [Button, Chip, Field, Input, NgTemplateOutlet, TranslatePipe, Weekdays],
  template: `
    <form class="form" (submit)="save($event)">
      <h2 class="title">{{ 'onboarding.field.' + field | translate }}</h2>
      @switch (field) {
        @case ('goal') {
          <div class="chips" role="group" [attr.aria-label]="'onboarding.field.goal' | translate">
            @for (goal of goals; track goal) {
              <button
                gpChip
                type="button"
                [selected]="choice() === goal"
                (click)="choice.set(goal)"
              >
                {{ 'profile.goal.value.' + goal | translate }}
              </button>
            }
          </div>
        }
        @case ('secondary_goal') {
          <div
            class="chips"
            role="group"
            [attr.aria-label]="'onboarding.field.secondary_goal' | translate"
          >
            @for (goal of goals; track goal) {
              <button
                gpChip
                type="button"
                [selected]="choice() === goal"
                (click)="choice.set(goal)"
              >
                {{ 'profile.goal.value.' + goal | translate }}
              </button>
            }
          </div>
        }
        @case ('experience') {
          <div
            class="chips"
            role="group"
            [attr.aria-label]="'onboarding.field.experience' | translate"
          >
            @for (level of levels; track level) {
              <button
                gpChip
                type="button"
                [selected]="choice() === level"
                (click)="choice.set(level)"
              >
                {{ 'profile.experience.value.' + level | translate }}
              </button>
            }
          </div>
        }
        @case ('preferred_days') {
          <gp-weekdays
            [label]="'onboarding.field.preferred_days' | translate"
            [value]="weekdays()"
            (valueChange)="weekdays.set($event)"
          />
        }
        @case ('location_detection') {
          <ng-container [ngTemplateOutlet]="yesNo" />
        }
        @case ('auto_update') {
          <ng-container [ngTemplateOutlet]="yesNo" />
        }
        @case ('gym') {
          @if (candidates().length > 0) {
            <div class="chips" role="group" [attr.aria-label]="'onboarding.field.gym' | translate">
              @for (candidate of candidates(); track candidate.id) {
                <button
                  gpChip
                  type="button"
                  [selected]="choice() === candidate.id"
                  (click)="choice.set(candidate.id)"
                >
                  {{ candidate.name }}
                </button>
              }
            </div>
          }
          <gp-field
            [label]="'onboarding.sheet.gymSearch' | translate"
            [hint]="'onboarding.sheet.gymHint' | translate"
          >
            <input
              gpInput
              type="text"
              data-testid="onboarding-sheet-text"
              [value]="text()"
              (input)="text.set($any($event.target).value)"
            />
          </gp-field>
          <button
            gpChip
            type="button"
            [selected]="choice() === 'none'"
            (click)="choice.set('none')"
          >
            {{ 'onboarding.value.gymNone' | translate }}
          </button>
        }
        @case ('limitations') {
          @if (health) {
            <div
              class="chips"
              role="group"
              [attr.aria-label]="'profile.limitations.areas' | translate"
            >
              <h3 class="label">{{ 'profile.limitations.areas' | translate }}</h3>
              @for (area of areas; track area) {
                <button
                  gpChip
                  type="button"
                  [selected]="bodyAreas().includes(area)"
                  (click)="toggleArea(area)"
                >
                  {{ 'profile.limitations.area.' + area | translate }}
                </button>
              }
            </div>
            <div
              class="chips"
              role="group"
              [attr.aria-label]="'profile.limitations.movements' | translate"
            >
              <h3 class="label">{{ 'profile.limitations.movements' | translate }}</h3>
              @for (movement of movements; track movement) {
                <button
                  gpChip
                  type="button"
                  [selected]="avoided().includes(movement)"
                  (click)="toggleMovement(movement)"
                >
                  {{ 'profile.limitations.movement.' + movement | translate }}
                </button>
              }
            </div>
          } @else {
            <p class="hint">{{ 'onboarding.sheet.healthLocked' | translate }}</p>
          }
        }
        @case ('preferences') {
          <gp-field
            [label]="'onboarding.sheet.favorites' | translate"
            [hint]="'onboarding.sheet.listHint' | translate"
          >
            <input
              gpInput
              type="text"
              data-testid="onboarding-sheet-text"
              [value]="text()"
              (input)="text.set($any($event.target).value)"
            />
          </gp-field>
          <gp-field
            [label]="'onboarding.sheet.disliked' | translate"
            [hint]="'onboarding.sheet.listHint' | translate"
          >
            <input
              gpInput
              type="text"
              [value]="second()"
              (input)="second.set($any($event.target).value)"
            />
          </gp-field>
        }
        @case ('exclusions') {
          <gp-field
            [label]="'onboarding.field.exclusions' | translate"
            [hint]="'onboarding.sheet.listHint' | translate"
          >
            <input
              gpInput
              type="text"
              data-testid="onboarding-sheet-text"
              [value]="text()"
              (input)="text.set($any($event.target).value)"
            />
          </gp-field>
        }
        @case ('notes') {
          <gp-field
            [label]="'onboarding.field.notes' | translate"
            [hint]="'onboarding.sheet.notesHint' | translate"
          >
            <textarea
              gpInput
              rows="4"
              data-testid="onboarding-sheet-text"
              [value]="text()"
              (input)="text.set($any($event.target).value)"
            ></textarea>
          </gp-field>
        }
        @default {
          <gp-field
            [label]="'onboarding.field.' + field | translate"
            [error]="invalid() ? ('onboarding.sheet.range' | translate: range) : null"
          >
            <input
              gpInput
              type="number"
              inputmode="numeric"
              data-testid="onboarding-sheet-number"
              [min]="range.min"
              [max]="range.max"
              [value]="text()"
              (input)="text.set($any($event.target).value)"
            />
          </gp-field>
        }
      }

      <ng-template #yesNo>
        <div class="chips" role="group" [attr.aria-label]="'onboarding.field.' + field | translate">
          <button gpChip type="button" [selected]="choice() === 'yes'" (click)="choice.set('yes')">
            {{ 'onboarding.value.yes' | translate }}
          </button>
          <button gpChip type="button" [selected]="choice() === 'no'" (click)="choice.set('no')">
            {{ 'onboarding.value.no' | translate }}
          </button>
        </div>
      </ng-template>

      <div class="actions">
        <button gpButton type="submit" data-testid="onboarding-sheet-save" [disabled]="!canSave()">
          {{ 'onboarding.sheet.save' | translate }}
        </button>
        @if (!required) {
          <button gpButton="text" type="button" (click)="clear()">
            {{ 'onboarding.sheet.clear' | translate }}
          </button>
        }
      </div>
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
    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }
    .label {
      flex-basis: 100%;
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
    .hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OnboardingFieldSheet {
  private readonly ref = inject<SheetRef<FieldSheetResult>>(SheetRef);
  private readonly data = inject<FieldSheetData>(SHEET_DATA);

  protected readonly field = this.data.field;
  protected readonly health = this.data.health;
  protected readonly required = REQUIRED_FIELDS.includes(this.field);
  protected readonly goals = FITNESS_GOALS;
  protected readonly levels = EXPERIENCE_LEVELS;
  protected readonly areas = BODY_AREAS;
  protected readonly movements = AVOIDED_MOVEMENTS;
  protected readonly range =
    this.field === 'days_per_week'
      ? ONBOARDING_LIMITS.days
      : this.field === 'session_minutes'
        ? ONBOARDING_LIMITS.minutes
        : ONBOARDING_LIMITS.years;

  protected readonly choice = signal<string | null>(initialChoice(this.data));
  protected readonly text = signal(initialText(this.data));
  protected readonly second = signal(
    this.field === 'preferences' ? names(record(this.data.value)['disliked']).join(', ') : '',
  );
  protected readonly weekdays = signal<readonly IsoWeekday[]>(
    strings(this.data.value)
      .map(
        (day) => (WEEKDAY_NAMES.indexOf(day as (typeof WEEKDAY_NAMES)[number]) + 1) as IsoWeekday,
      )
      .filter((day) => day > 0),
  );
  protected readonly bodyAreas = signal<readonly BodyArea[]>(
    strings(record(this.data.value)['bodyAreas']) as BodyArea[],
  );
  protected readonly avoided = signal<readonly AvoidedMovement[]>(
    strings(record(this.data.value)['avoidedMovements']) as AvoidedMovement[],
  );
  protected readonly candidates = computed(() => {
    const value = record(this.data.value);
    if (value['kind'] !== 'choice' || !Array.isArray(value['candidates'])) return [];
    return (value['candidates'] as unknown[])
      .map(record)
      .filter((candidate) => typeof candidate['id'] === 'string')
      .map((candidate) => ({
        id: candidate['id'] as string,
        name: typeof candidate['name'] === 'string' ? candidate['name'] : '',
      }));
  });

  private readonly number = computed(() => {
    const raw = this.text().trim();
    if (!/^\d+$/.test(raw)) return null;
    const value = Number(raw);
    return value >= this.range.min && value <= this.range.max ? value : null;
  });
  protected readonly invalid = computed(() => this.text().trim() !== '' && this.number() === null);

  protected readonly canSave = computed(() => this.result() !== undefined);

  /** Wert für den Server; `undefined`, solange nichts Gültiges gewählt ist. */
  private readonly result = computed<unknown>(() => {
    switch (this.field) {
      case 'goal':
      case 'secondary_goal':
      case 'experience':
        return this.choice() ?? undefined;
      case 'training_years':
      case 'days_per_week':
      case 'session_minutes':
        return this.number() ?? undefined;
      case 'preferred_days':
        return this.weekdays().length
          ? [...this.weekdays()].sort().map((day) => WEEKDAY_NAMES[day - 1])
          : undefined;
      case 'location_detection':
      case 'auto_update':
        return this.choice() === null ? undefined : this.choice() === 'yes';
      case 'gym': {
        const choice = this.choice();
        if (choice === 'none') return { kind: 'none' };
        const text = this.text().trim();
        if (text) return text;
        const candidate = this.candidates().find((entry) => entry.id === choice);
        if (candidate) return { kind: 'gym', id: candidate.id };
        const current = record(this.data.value);
        return typeof current['id'] === 'string'
          ? { kind: current['kind'], id: current['id'] }
          : undefined;
      }
      case 'limitations': {
        // Freitext aus dem Gespräch („Knie zwickt manchmal“) bleibt beim Ändern der Bereiche erhalten
        const note = record(this.data.value)['note'];
        const kept = typeof note === 'string' && note.trim() ? note : null;
        return this.health && (this.bodyAreas().length || this.avoided().length || kept)
          ? {
              bodyAreas: this.bodyAreas(),
              avoidedMovements: this.avoided(),
              ...(kept ? { note: kept } : {}),
            }
          : undefined;
      }
      case 'preferences': {
        const favorites = list(this.text());
        const disliked = list(this.second());
        return favorites.length || disliked.length ? { favorites, disliked } : undefined;
      }
      case 'exclusions': {
        const items = list(this.text());
        return items.length ? items : undefined;
      }
      case 'notes': {
        const notes = this.text()
          .split('\n')
          .map((line) => line.trim())
          .filter(Boolean);
        return notes.length ? notes : undefined;
      }
    }
  });

  protected toggleArea(area: BodyArea): void {
    this.bodyAreas.update((areas) =>
      areas.includes(area) ? areas.filter((entry) => entry !== area) : [...areas, area],
    );
  }

  protected toggleMovement(movement: AvoidedMovement): void {
    this.avoided.update((movements) =>
      movements.includes(movement)
        ? movements.filter((entry) => entry !== movement)
        : [...movements, movement],
    );
  }

  protected save(event: Event): void {
    event.preventDefault();
    const value = this.result();
    if (value === undefined) return;
    this.ref.close({ value });
  }

  protected clear(): void {
    this.ref.close({ value: null });
  }
}

function initialChoice(data: FieldSheetData): string | null {
  const value = data.value;
  if (typeof value === 'string') return value;
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  if (data.field === 'gym' && record(value)['kind'] === 'none') return 'none';
  return null;
}

function initialText(data: FieldSheetData): string {
  const value = data.value;
  if (typeof value === 'number') return String(value);
  if (data.field === 'preferences') return names(record(value)['favorites']).join(', ');
  if (data.field === 'exclusions')
    return (Array.isArray(value) ? names(value) : names(record(value)['exercises'])).join(', ');
  if (data.field === 'notes') return strings(value).join('\n');
  return '';
}

function names(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => (typeof item === 'string' ? item : String(record(item)['name'] ?? '')))
    .filter(Boolean);
}

function list(text: string): string[] {
  return text
    .split(/[,;\n]/)
    .map((item) => item.trim())
    .filter(Boolean);
}
