import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map, startWith } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import {
  type FoodEntry,
  type FrequentFood,
  type FoodInput,
  WATER_STEPS,
  byMeal,
  frequentFoods,
  mealForTime,
  noonOf,
  progress,
  shiftDay,
  totals,
} from '../../core/nutrition/nutrition';
import { NutritionService } from '../../core/nutrition/nutrition.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import { SettingsService } from '../../core/settings/settings.service';
import { HeaderAction } from '../../layout/header-action';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { type EntrySheetData, type EntrySheetResult, NutritionEntrySheet } from './entry-sheet';
import type { FoodPhotoSheetData } from './food-photo-sheet';
import { NutritionGoalsSheet } from './goals-sheet';

/** Wie weit ein waagerechtes Wischen gehen muss, damit der Tag wechselt (px); senkrecht darf es kaum abweichen. */
const SWIPE_MIN = 60;
const SWIPE_MAX_DRIFT = 40;
/** Wie oft die Seite prüft, ob ein neuer Tag begonnen hat (ms). */
const DAY_CHECK_MS = 60_000;
/** Tage in der Spalte „Letzte Tage“ (Desktop, FA-NUTR-06). */
const HISTORY_DAYS = 7;
const DAY_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

interface Macro {
  readonly key: 'proteinG' | 'carbsG' | 'fatG';
  readonly value: number;
  readonly goal: number;
  readonly percent: number;
}

/**
 * Bildschirm `Ernaehrung` (#93, docs/04 §5.10, FA-NUTR-01 bis 07): Datumswahl mit Pfeilen und Wischen, verbleibende
 * Kalorien als Hero-Kennzahl, Makronährstoffe, Wasser mit Schnelltasten und Rückgängig (auch über das Ziel hinaus),
 * Tages-Timeline nach Mahlzeiten, „Häufig“ zum erneuten Eintragen mit einem Tippen und schwebend „Eintrag hinzufügen“.
 * Ziele über die Kopfzeile. Tablet zwei Spalten, Desktop zusätzlich die letzten Tage. Alles lokal, also auch offline.
 * Der Tag steht in der URL (`?day=2026-11-26`).
 */
@Component({
  selector: 'gp-nutrition',
  imports: [Button, Card, HeaderAction, Icon, Skeleton, TranslatePipe],
  templateUrl: './nutrition.html',
  styleUrl: './nutrition.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Nutrition {
  protected readonly nutrition = inject(NutritionService);
  protected readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sheets = inject(SheetService);
  private readonly toasts = inject(ToastService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly now = inject(LOCAL_NOW);

  /** „Foto“ nur mit „KI-Trainer verwenden“ (ADR 0128). */
  protected readonly photoEnabled = inject(SettingsService).aiEnabled;

  private readonly lang = toSignal(
    this.translate.onLangChange.pipe(
      map((event) => event.lang),
      startWith(this.translate.getCurrentLang()),
    ),
  );

  protected readonly waterSteps = WATER_STEPS;
  protected readonly today = signal(this.nutrition.today());

  private readonly requested = toSignal(
    this.route.queryParamMap.pipe(map((params) => params.get('day'))),
    { initialValue: null },
  );

  /** Gezeigter Tag; nie nach heute. */
  protected readonly date = computed(() => {
    const day = this.requested();
    return day && DAY_PATTERN.test(day) && day <= this.today() ? day : this.today();
  });

  protected readonly loading = computed(() => this.nutrition.entries() === null);
  protected readonly entries = computed(() => {
    this.nutrition.entries();
    return this.nutrition.entriesOn(this.date());
  });
  protected readonly goals = computed(() => {
    this.nutrition.days();
    this.nutrition.goals();
    return this.nutrition.goalsOn(this.date());
  });
  protected readonly water = computed(() => {
    this.nutrition.days();
    return this.nutrition.dayOn(this.date())?.waterMl ?? 0;
  });
  protected readonly eaten = computed(() => totals(this.entries()));
  protected readonly remaining = computed(() => this.goals().kcal - this.eaten().kcal);
  protected readonly kcalPercent = computed(() =>
    Math.round(progress(this.eaten().kcal, this.goals().kcal) * 100),
  );
  protected readonly waterPercent = computed(() =>
    Math.round(progress(this.water(), this.goals().waterMl) * 100),
  );

  protected readonly macros = computed<Macro[]>(() => {
    const eaten = this.eaten();
    const goals = this.goals();
    return (['proteinG', 'carbsG', 'fatG'] as const).map((key) => ({
      key,
      value: eaten[key],
      goal: goals[key],
      percent: Math.round(progress(eaten[key], goals[key]) * 100),
    }));
  });

  protected readonly meals = computed(() => byMeal(this.entries()));
  protected readonly frequent = computed(() => frequentFoods(this.nutrition.entries() ?? []));

  /** Letzte Tage bis zum gezeigten (Desktop). */
  protected readonly history = computed(() => {
    this.nutrition.entries();
    this.nutrition.days();
    const end = this.today();
    return Array.from({ length: HISTORY_DAYS }, (_, index) => {
      const date = shiftDay(end, -index);
      const eaten = totals(this.nutrition.entriesOn(date));
      return {
        date,
        kcal: eaten.kcal,
        goal: this.nutrition.goalsOn(date).kcal,
        water: this.nutrition.dayOn(date)?.waterMl ?? 0,
      };
    });
  });

  /** Zuletzt hinzugefügtes Wasser am gezeigten Tag, für „Rückgängig“. */
  protected readonly lastWater = signal<{ date: string; ml: number } | null>(null);

  protected readonly dayLabel = computed(() => {
    this.lang();
    const date = this.date();
    const formatted = this.format.date(noonOf(date), 'long');
    if (date === this.today()) return this.text('nutrition.page.today', { date: formatted });
    if (date === shiftDay(this.today(), -1))
      return this.text('nutrition.page.yesterday', { date: formatted });
    return formatted;
  });

  private swipeStart: { x: number; y: number } | null = null;

  constructor() {
    // Bleibt die Seite über Mitternacht offen, zeigt und beschreibt sie danach den neuen Tag
    const timer = setInterval(() => this.refreshToday(), DAY_CHECK_MS);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
    // Rückgängig gilt nur für den Tag, an dem das Wasser dazukam
    effect(() => {
      const date = this.date();
      untracked(() => {
        if (this.lastWater()?.date !== date) this.lastWater.set(null);
      });
    });
  }

  /** Heute neu bestimmen (Signal meldet nur bei einem anderen Tag). */
  private refreshToday(): void {
    this.today.set(this.nutrition.today());
  }

  protected text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params);
  }

  protected historyLabel(date: string): string {
    this.lang();
    return (
      this.format.date(noonOf(date), 'weekday') + ', ' + this.format.date(noonOf(date), 'short')
    );
  }

  protected mealTime(entries: readonly FoodEntry[]): string | null {
    const first = entries.find((entry) => entry.eatenAt);
    return first?.eatenAt ? this.format.date(first.eatenAt, 'time') : null;
  }

  protected go(days: number): void {
    this.show(shiftDay(this.date(), days));
  }

  protected show(date: string): void {
    this.refreshToday();
    if (date > this.today()) return;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { day: date === this.today() ? null : date },
      replaceUrl: true,
    });
  }

  protected canGoForward(): boolean {
    return this.date() < this.today();
  }

  protected swipeDown(event: PointerEvent): void {
    if (event.pointerType === 'mouse') return;
    this.swipeStart = { x: event.clientX, y: event.clientY };
  }

  protected swipeUp(event: PointerEvent): void {
    const start = this.swipeStart;
    this.swipeStart = null;
    if (!start) return;
    const dx = event.clientX - start.x;
    const dy = Math.abs(event.clientY - start.y);
    if (Math.abs(dx) < SWIPE_MIN || dy > SWIPE_MAX_DRIFT) return;
    // Nach links wischen zeigt den nächsten Tag, nach rechts den vorherigen (wie Blättern)
    if (dx < 0 && this.canGoForward()) this.go(1);
    else if (dx > 0) this.go(-1);
  }

  protected async addWater(ml: number): Promise<void> {
    this.refreshToday();
    const date = this.date();
    await this.nutrition.addWater(date, ml);
    this.lastWater.set({ date, ml });
  }

  protected async undoWater(): Promise<void> {
    const last = this.lastWater();
    if (!last) return;
    this.lastWater.set(null);
    await this.nutrition.addWater(last.date, -last.ml);
    this.toasts.show(
      this.text('nutrition.water.undone', { amount: this.format.water(last.ml, 'ml') }),
    );
  }

  protected async openGoals(): Promise<void> {
    const goals = await this.sheets.open(NutritionGoalsSheet, {
      label: this.text('nutrition.goals.title'),
      data: this.nutrition.goals(),
    }).result;
    if (!goals) return;
    await this.nutrition.saveGoals(goals);
    this.toasts.show(this.text('nutrition.goals.saved'));
  }

  protected async add(): Promise<void> {
    const result = await this.openEntry({ meal: mealForTime(this.now()) });
    if (result?.action !== 'save') return;
    this.refreshToday();
    await this.nutrition.add(this.date(), result.input);
    this.toasts.show(this.text('nutrition.entry.added', { name: result.input.name.trim() }));
  }

  /** Essen per Foto (ADR 0128): je bestätigtem Lebensmittel ein Eintrag am gezeigten Tag. */
  protected async addFromPhoto(): Promise<void> {
    const { FoodPhotoSheet } = await import('./food-photo-sheet');
    const inputs = await this.sheets.open<FoodInput[], FoodPhotoSheetData>(FoodPhotoSheet, {
      label: this.text('nutrition.photo.title'),
      data: { meal: mealForTime(this.now()) },
    }).result;
    if (!inputs?.length) return;
    this.refreshToday();
    const date = this.date();
    for (const input of inputs) await this.nutrition.add(date, input);
    this.toasts.show(
      inputs.length === 1
        ? this.text('nutrition.entry.added', { name: inputs[0]!.name })
        : this.text('nutrition.photo.added', { count: inputs.length }),
    );
  }

  protected async edit(entry: FoodEntry): Promise<void> {
    const result = await this.openEntry({ entry, meal: entry.meal });
    if (!result) return;
    if (result.action === 'save') {
      await this.nutrition.update(entry, result.input);
      return;
    }
    await this.nutrition.remove(entry);
    this.toasts.show(this.text('nutrition.entry.deleted', { name: entry.name }), {
      actionLabel: this.text('nutrition.undo'),
      action: () => void this.nutrition.restore(entry),
    });
  }

  protected async repeat(food: FrequentFood): Promise<void> {
    const { name, kcal, proteinG, carbsG, fatG } = food.template;
    this.refreshToday();
    await this.nutrition.add(this.date(), {
      name,
      kcal,
      proteinG,
      carbsG,
      fatG,
      meal: mealForTime(this.now()),
    });
    this.toasts.show(this.text('nutrition.entry.added', { name }));
  }

  protected toggleFavorite(entry: FoodEntry): Promise<void> {
    return this.nutrition.toggleFavorite(entry);
  }

  private openEntry(data: EntrySheetData): Promise<EntrySheetResult | undefined> {
    return this.sheets.open<EntrySheetResult, EntrySheetData>(NutritionEntrySheet, {
      label: this.text(data.entry ? 'nutrition.entry.editTitle' : 'nutrition.entry.addTitle'),
      data,
    }).result;
  }
}
