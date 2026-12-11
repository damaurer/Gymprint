import {
  ChangeDetectionStrategy,
  Component,
  type ElementRef,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { BackStackService } from '../../core/navigation/back-stack.service';
import { normalizeSearchText } from '../../core/exercises/exercise-search';
import { NumberPipe } from '../../core/format/format.pipes';
import type { Plan } from '../../core/plans/plan';
import { planMinutes } from '../../core/plans/plan-duration';
import { PLAN_FILE_ACCEPT } from '../../core/plans/plan-file';
import { PlanFileService } from '../../core/plans/plan-file.service';
import { PlanService } from '../../core/plans/plan.service';
import { Icon } from '../../shared/icon/icon';
import { ActionBar } from '../../shared/ui/action-bar/action-bar';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { OnboardingInvite, onboardingInviteVisible } from '../onboarding/onboarding-invite';
import { PlanImportSheet, type PlanImportSheetData } from './plan-import-sheet';
import { PlanMenu, type PlanMenuData } from './plan-menu';

/** Query-Parameter, mit dem der Service Worker nach „Teilen → Gymprint“ auf die Liste leitet (#63). */
export const SHARED_IMPORT_PARAM = 'import';
export const SHARED_IMPORT_VALUE = 'shared';

/** Geschätzte Dauer in ganzen Minuten (aus `core/plans/plan-duration`, auch für das Dashboard). */
export { planMinutes };

/**
 * Bildschirm `Plaene` (#59, docs/04 §5.4): Suchfeld, Plankarten mit Name, Herkunftskennzeichen (FA-PLAN-11), Tags,
 * Übungsanzahl und geschätzter Dauer, je Karte Start und Menü (`PlanMenue`). Auf dem Smartphone untereinander, ab
 * Stufe M zwei, ab XL drei Spalten wie in den Artboards. Liest nur den lokalen Stand, also auch offline. „Importieren“
 * öffnet eine Plandatei im Import-Dialog (#63), ebenso eine über das Teilen-Menü übergebene (`?import=shared`).
 */
@Component({
  selector: 'gp-plan-list',
  imports: [
    ActionBar,
    Button,
    EmptyState,
    Icon,
    NumberPipe,
    OnboardingInvite,
    RouterLink,
    Skeleton,
    TranslatePipe,
  ],
  template: `
    <input
      #fileInput
      class="file"
      type="file"
      tabindex="-1"
      aria-hidden="true"
      data-testid="plan-import-file"
      [accept]="accept"
      (change)="picked($event)"
    />
    @let all = plans();
    @if (all === null) {
      <div class="loading" aria-busy="true">
        <p class="hint" role="status">{{ 'plans.list.loading' | translate }}</p>
        <gp-skeleton class="card-skeleton" />
        <gp-skeleton class="card-skeleton" />
      </div>
    } @else if (all.length === 0 && invite()) {
      <!-- Ohne Plan: KI-Fragebogen als empfohlener Einstieg, eigener Plan und Import daneben -->
      <gp-onboarding-invite class="invite" [highlight]="true" [level]="2">
        <a
          gpButton="secondary"
          gpInviteAlt
          class="alt"
          data-testid="plan-create-first"
          routerLink="/plans/new"
        >
          <gp-icon name="plus" />
          {{ 'onboardingInvite.manual' | translate }}
        </a>
        <button
          gpButton="text"
          gpInviteAlt
          class="alt"
          type="button"
          data-testid="plan-import"
          (click)="chooseFile()"
        >
          <gp-icon name="upload" />
          {{ 'plans.list.import' | translate }}
        </button>
      </gp-onboarding-invite>
    } @else if (all.length === 0) {
      <gp-empty-state
        icon="plans"
        [title]="'plans.list.emptyTitle' | translate"
        [text]="'plans.list.emptyText' | translate"
      >
        <a gpButton gpEmptyAction data-testid="plan-create-first" routerLink="/plans/new">
          <gp-icon name="plus" />
          {{ 'plans.list.emptyAction' | translate }}
        </a>
        <button
          gpButton="secondary"
          gpEmptyAction
          type="button"
          data-testid="plan-import"
          (click)="chooseFile()"
        >
          <gp-icon name="upload" />
          {{ 'plans.list.import' | translate }}
        </button>
      </gp-empty-state>
    } @else {
      <p class="subtitle" data-testid="plan-count">
        {{
          all.length === 1
            ? ('plans.list.countOne' | translate)
            : ('plans.list.count' | translate: { count: all.length | gpNumber })
        }}
      </p>
      <label class="search">
        <gp-icon name="search" />
        <input
          class="gp-input"
          type="search"
          data-gp-search
          data-testid="plan-search"
          autocomplete="off"
          enterkeyhint="search"
          [attr.aria-label]="'plans.list.searchLabel' | translate"
          [placeholder]="'plans.list.searchPlaceholder' | translate"
          [value]="query()"
          (input)="query.set($any($event.target).value)"
        />
      </label>

      @if (results().length > 0) {
        <ul
          class="cards"
          role="list"
          data-testid="plan-list"
          [attr.aria-label]="'plans.list.listLabel' | translate"
        >
          @for (plan of results(); track plan.id) {
            <li class="card" [attr.data-plan-id]="plan.id">
              <div class="text">
                <h2 class="name">
                  <a class="name-link" [routerLink]="['/plans', plan.id]">{{ plan.name }}</a>
                  @if (plan.origin === 'ai_plan' || plan.origin === 'ai_program') {
                    <span class="ai">{{ 'plan.origin.' + plan.origin | translate }}</span>
                  }
                </h2>
                @if (plan.tags.length > 0) {
                  <ul class="tags" role="list">
                    @for (tag of plan.tags; track tag) {
                      <li class="tag">{{ 'plan.tag.' + tag | translate }}</li>
                    }
                  </ul>
                }
                <p class="meta">
                  {{
                    plan.exercises.length === 1
                      ? ('plans.list.exercisesOne' | translate)
                      : ('plans.list.exercises' | translate: { count: plan.exercises.length })
                  }}
                  @if (minutes(plan); as minutes) {
                    · {{ 'plans.list.duration' | translate: { minutes: minutes | gpNumber } }}
                  }
                </p>
              </div>
              <!-- Startet das Training mit diesem Plan (#65) -->
              <a
                class="start"
                routerLink="/workout"
                [queryParams]="{ plan: plan.id }"
                [attr.aria-label]="'plans.list.start' | translate: { name: plan.name }"
              >
                <gp-icon name="play" />
              </a>
              <button
                gpButton="icon"
                type="button"
                aria-haspopup="dialog"
                [attr.aria-label]="'plans.list.menu' | translate: { name: plan.name }"
                (click)="openMenu(plan)"
              >
                <gp-icon name="more-vertical" />
              </button>
            </li>
          }
        </ul>
      } @else {
        <div class="no-results" data-testid="plan-no-results">
          <p>{{ 'plans.list.noResults' | translate: { query: query().trim() } }}</p>
          <button gpButton="secondary" type="button" (click)="query.set('')">
            {{ 'plans.list.resetSearch' | translate }}
          </button>
        </div>
      }

      <gp-action-bar class="new">
        <a gpButton="secondary" data-testid="plan-new" routerLink="/plans/new">
          <gp-icon name="plus" />
          {{ 'plans.list.new' | translate }}
        </a>
        <button gpButton="secondary" type="button" data-testid="plan-import" (click)="chooseFile()">
          <gp-icon name="upload" />
          {{ 'plans.list.import' | translate }}
        </button>
      </gp-action-bar>
    }
  `,
  styles: `
    @use 'breakpoints' as bp;

    :host {
      display: grid;
      gap: var(--gp-space-4);
      /* Platz unter der Liste für die schwebende Schaltfläche „Neuer Plan“ */
      padding-bottom: calc(var(--gp-space-8) * 2);
    }

    .file {
      display: none;
    }

    .invite {
      max-width: 40rem;
    }

    .alt {
      width: 100%;
      justify-content: center;
    }

    .subtitle,
    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .loading {
      display: grid;
      gap: var(--gp-space-3);
    }

    .card-skeleton {
      height: 104px;
    }

    .search {
      position: relative;
      display: block;
    }

    .search gp-icon {
      position: absolute;
      top: 50%;
      left: var(--gp-space-4);
      color: var(--gp-color-text-muted);
      transform: translateY(-50%);
      pointer-events: none;
    }

    .search input {
      padding-left: calc(var(--gp-space-4) * 2 + 20px);
    }

    .cards {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .card {
      position: relative;
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      padding: var(--gp-space-4);
      border: 1px solid transparent;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-surface);
    }

    .card:hover,
    .card:focus-within {
      border-color: var(--gp-color-outline);
    }

    .text {
      display: grid;
      flex: 1;
      gap: var(--gp-space-2);
      min-width: 0;
    }

    .name {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      font: var(--gp-text-title-m);
    }

    .name-link {
      overflow-wrap: anywhere;
      color: var(--gp-color-text);
      text-decoration: none;
    }

    /* Ganze Karte antippbar; Start und Menü liegen darüber */
    .name-link::after {
      content: '';
      position: absolute;
      inset: 0;
      border-radius: inherit;
    }

    .name-link:focus-visible {
      outline: none;
    }

    .card:has(.name-link:focus-visible) {
      outline: 2px solid var(--gp-color-action-text);
      outline-offset: 2px;
    }

    .start,
    button {
      position: relative;
      z-index: 1;
    }

    .ai {
      padding: 2px var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background:
        linear-gradient(var(--gp-color-ai-tint), var(--gp-color-ai-tint)), var(--gp-color-surface);
      color: var(--gp-color-ai-text);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      white-space: nowrap;
    }

    .tags {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-1);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .tag {
      padding: 2px var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .meta {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .start {
      display: grid;
      flex: none;
      place-items: center;
      width: var(--gp-mic-min);
      height: var(--gp-mic-min);
      border: 1px solid var(--gp-color-action);
      border-radius: var(--gp-radius-full);
      color: var(--gp-color-action-text);
    }

    .start:hover {
      background: var(--gp-color-action-tint);
    }

    .no-results {
      display: grid;
      gap: var(--gp-space-3);
      color: var(--gp-color-text-secondary);
    }

    @include bp.from(bp.$medium) {
      .cards {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        align-items: start;
      }
    }

    @include bp.from(bp.$large) {
      :host {
        padding-bottom: 0;
      }

      .new {
        order: -1;
      }
    }

    @include bp.from(bp.$xlarge) {
      .cards {
        grid-template-columns: repeat(3, minmax(0, 1fr));
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PlanList {
  private readonly service = inject(PlanService);
  private readonly sheets = inject(SheetService);
  private readonly translate = inject(TranslateService);

  private readonly files = inject(PlanFileService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly toasts = inject(ToastService);
  private readonly backStack = inject(BackStackService);
  private readonly fileInput = viewChild.required<ElementRef<HTMLInputElement>>('fileInput');

  protected readonly plans = this.service.plans;
  /** Einladung zum KI-Fragebogen, solange noch kein Plan da ist. */
  protected readonly invite = onboardingInviteVisible();
  protected readonly accept = PLAN_FILE_ACCEPT;
  protected readonly query = signal('');
  protected readonly minutes = planMinutes;

  /** Suche nach Name und Tags (FA-PLAN-01), ohne Rücksicht auf Groß- und Kleinschreibung und Umlaute. */
  protected readonly results = computed(() => {
    const plans = this.plans() ?? [];
    const query = normalizeSearchText(this.query());
    if (!query) return plans;
    return plans.filter((plan) =>
      normalizeSearchText(
        [plan.name, ...plan.tags.map((tag) => this.translate.instant(`plan.tag.${tag}`))].join(' '),
      ).includes(query),
    );
  });

  constructor() {
    if (this.route.snapshot.queryParamMap.get(SHARED_IMPORT_PARAM) === SHARED_IMPORT_VALUE)
      void this.importShared();
  }

  protected chooseFile(): void {
    const input = this.fileInput().nativeElement;
    input.value = '';
    input.click();
  }

  protected picked(event: Event): void {
    const file = (event.target as HTMLInputElement).files?.[0];
    if (file) void this.openImport(file);
  }

  /** Datei aus dem Teilen-Menü: erst den Parameter entfernen (eine Navigation schließt offene Sheets), dann öffnen. */
  private async importShared(): Promise<void> {
    const file = await this.files.takeSharedFile();
    await this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { [SHARED_IMPORT_PARAM]: null },
      queryParamsHandling: 'merge',
      replaceUrl: true,
    });
    await this.openImport(file);
  }

  /** Nach dem Import den neuen Plan öffnen, erst wenn das Sheet seinen Historieneintrag zurückgenommen hat. */
  private async openImport(file: Blob | null): Promise<void> {
    const id = await this.sheets.open<string, PlanImportSheetData>(PlanImportSheet, {
      label: this.translate.instant('plans.import.title') as string,
      data: { file },
    }).result;
    if (!id) return;
    this.toasts.show(this.translate.instant('plans.import.done') as string);
    await this.backStack.settled();
    // Der Router gleicht das popstate des Sheets erst im nächsten Task ab; sonst überholte es die Navigation
    await new Promise((resolve) => setTimeout(resolve));
    await this.router.navigate(['/plans', id]);
  }

  protected openMenu(plan: Plan): void {
    this.sheets.open<unknown, PlanMenuData>(PlanMenu, {
      label: plan.name,
      data: { id: plan.id, name: plan.name },
    });
  }
}
