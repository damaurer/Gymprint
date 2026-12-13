import { BreakpointObserver } from '@angular/cdk/layout';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { type Gym, isHomegym } from '../../core/gyms/gym';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { GymStore } from '../../core/gyms/gym.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { EquipmentAdder } from './equipment-adder';
import { EquipmentList } from './equipment-list';
import { ExecutableList } from './executable-list';
import { type FinishChoice, FinishSheet } from './finish-sheet';
import { SourceSheet, type SourceSheetData } from './source-sheet';

/**
 * Geräteliste beim Einrichten (#84; seit #135 nach Abhakliste oder „Ohne Vorlage“): oben der Zähler „3 Geräte erfasst ·
 * 42 Übungen ausführbar“ (#85, lokal nach FR-11), darunter die Geräte mit Anzahl und Gewichtsbereich, dazu „Als Kopie eines anderen
 * Gyms starten“ (nur solange das Gym leer ist) und „Gerät hinzufügen“; unten „Fertig“ mit der Frage nach festem Gym
 * oder Favorit. Ab Tablet quer rechts die Vorschau der ausführbaren Übungen (#85), live bei jeder Änderung.
 */
@Component({
  selector: 'gp-gym-setup',
  imports: [Button, EmptyState, EquipmentList, ExecutableList, Icon, Skeleton, TranslatePipe],
  template: `
    @if (gym(); as g) {
      <div class="layout" [class.wide]="wide()">
        <section class="main" aria-labelledby="gym-setup-title" data-testid="gym-setup">
          <h2 id="gym-setup-title" class="title">{{ g.name }}</h2>
          <p class="counter" role="status" data-testid="gym-setup-count">{{ countText() }}</p>
          @if (items().length > 0) {
            <gp-equipment-list
              [gymId]="g.id"
              [items]="items()"
              [wide]="wide()"
              [homegym]="homegym(g)"
            />
          } @else {
            <gp-empty-state
              icon="location"
              [title]="'gyms.page.equipmentEmptyTitle' | translate"
              [text]="'gyms.setup.empty' | translate"
            />
            <button
              gpButton="secondary"
              type="button"
              data-testid="gym-copy"
              (click)="chooseSource(g)"
            >
              <gp-icon name="copy" />{{ 'gyms.new.copy' | translate }}
            </button>
          }
          <button gpButton="secondary" type="button" data-testid="equipment-add" (click)="add(g)">
            <gp-icon name="plus" />{{ 'gyms.page.addEquipment' | translate }}
          </button>
        </section>
        @if (wide()) {
          <aside class="preview" aria-labelledby="gym-setup-preview">
            <h3 id="gym-setup-preview" class="label">{{ 'gyms.page.tabExercises' | translate }}</h3>
            <gp-executable-list [gymId]="g.id" [items]="items()" [editable]="true" />
          </aside>
        }
      </div>
      <div class="footer">
        <button gpButton="primary" type="button" data-testid="gym-done" (click)="finish(g)">
          {{ 'gyms.new.done' | translate }}
        </button>
      </div>
    } @else if (missing()) {
      <gp-empty-state
        icon="location"
        [title]="'gyms.page.notFoundTitle' | translate"
        [text]="'gyms.page.notFound' | translate"
      />
    } @else {
      <gp-skeleton />
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .layout {
      display: grid;
      gap: var(--gp-space-6);
    }

    .layout.wide {
      grid-template-columns: 3fr 2fr;
    }

    .main,
    .preview {
      display: grid;
      align-content: start;
      justify-items: start;
      gap: var(--gp-space-4);
    }

    .main > gp-equipment-list,
    .main > gp-empty-state {
      justify-self: stretch;
    }

    .title {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .counter {
      color: var(--gp-color-action-text);
      font-weight: 600;
    }

    .footer {
      position: sticky;
      bottom: 0;
      display: flex;
      justify-content: flex-end;
      padding: var(--gp-space-3) 0;
      background: var(--gp-color-ground);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymSetup {
  protected homegym(gym: Gym): boolean {
    return isHomegym(gym);
  }

  private readonly gyms = inject(GymStore);
  private readonly equipment = inject(EquipmentStore);
  private readonly adder = inject(EquipmentAdder);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly executability = inject(ExecutabilityService);

  /** Routenparameter. */
  readonly id = input.required<string>();

  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 900px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  private readonly loaded = signal<Gym | null>(null);
  protected readonly missing = signal(false);
  protected readonly gym = computed(() => {
    const loaded = this.loaded();
    return loaded ? (this.gyms.mirrored(loaded.id) ?? loaded) : null;
  });
  protected readonly items = computed(() => {
    const gym = this.gym();
    return gym ? this.equipment.inGym(gym.id) : [];
  });
  protected readonly countText = computed(() => {
    const count = this.items().length;
    const devices =
      count === 1 ? this.t('gyms.setup.countOne') : this.t('gyms.setup.count', { count });
    const gym = this.gym();
    const exercises = gym ? this.executability.executableIn(gym.id) : null;
    return exercises === null
      ? devices
      : `${devices} · ${
          exercises.length === 1
            ? this.t('gyms.setup.exercisesOne')
            : this.t('gyms.setup.exercises', { count: exercises.length })
        }`;
  });

  constructor() {
    effect(() => {
      const id = this.id();
      untracked(() => void this.load(id));
    });
  }

  protected add(gym: Gym): Promise<void> {
    return this.adder.add(gym.id, this.areas(), 'setup');
  }

  protected async chooseSource(gym: Gym): Promise<void> {
    const chosen = await this.sheets.open<Gym, SourceSheetData>(SourceSheet, {
      label: this.t('gyms.copy.title'),
      data: { excludeId: gym.id },
    }).result;
    if (!chosen) return;
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', gym.id, 'copy', chosen.id]);
  }

  protected async finish(gym: Gym): Promise<void> {
    const choice = await this.sheets.open<FinishChoice>(FinishSheet, {
      label: this.t('gyms.new.finishTitle'),
    }).result;
    if (choice === 'home') await this.gyms.setHomeGym(gym.id);
    if (choice === 'favorite') await this.gyms.toggleFavorite(gym.id);
    if (!choice) return;
    await this.backStack.beforeNavigation();
    await this.router.navigate(['/gyms', gym.id], { replaceUrl: true });
  }

  private areas(): string[] {
    return [
      ...new Set(
        this.items()
          .map((item) => item.area)
          .filter((area) => area !== null),
      ),
    ];
  }

  private async load(id: string): Promise<void> {
    this.missing.set(false);
    const result = await this.gyms.load(id).catch(() => null);
    if (id !== this.id()) return;
    if (!result) {
      this.missing.set(true);
      return;
    }
    this.loaded.set(result.gym);
    await this.equipment.refresh(result.gym.id).catch(() => false);
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
