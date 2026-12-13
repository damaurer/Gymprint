import { BreakpointObserver } from '@angular/cdk/layout';
import { NgTemplateOutlet } from '@angular/common';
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
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { map } from 'rxjs';

import { FormatService } from '../../core/format/format.service';
import {
  type Gym,
  canMaintainGym,
  gymAddressLine,
  isHomegym,
  isOwnHomegym,
  isSharedWithMe,
} from '../../core/gyms/gym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { GymStore, type LocalGymState } from '../../core/gyms/gym.service';
import { GymStockService } from '../../core/gyms/gym-stock.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { ConflictChoiceService } from '../../layout/conflict-choice.service';
import { HeaderAction } from '../../layout/header-action';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { type TabOption, TabPanel, Tabs } from '../../shared/ui/form/tabs';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../shared/ui/toast/toast.service';
import type { AbuseReportData, AbuseReportResult } from './abuse-report-sheet';
import { EquipmentAdder } from './equipment-adder';
import { EquipmentList } from './equipment-list';
import { ExecutableList } from './executable-list';
import { GymBadge } from './gym-badge';
import { GymHistory } from './gym-history';
import type { GymMasterResult } from './gym-master-sheet';
import type { GymMenuChoice, GymMenuData } from './gym-menu';
import { EndedHomegymNotice } from './ended-homegym-notice';
import type { HomegymShareData } from './homegym-share-sheet';

type Tab = 'equipment' | 'exercises';

/**
 * Bildschirm `Gym` (#82, docs/04 §5.18): Kopf mit Name, Anbieter, Adresse und „zuletzt aktualisiert vor …“, Zähler für
 * Geräte und ausführbare Übungen, „Als festes Gym hinterlegen“ bzw. Kennzeichen „Festes Gym“, „Anbieter hinterlegen“
 * (nur mit Anbieter) und Favorit. Darunter die Reiter „Geräte“ (#84: echte Daten, „Stimmt“, Wischen und Zeilenmenü,
 * schwebend „Gerät hinzufügen“) und „Ausführbare Übungen“ (#85: Liste mit Filter, Suche und „Hier nicht möglich“,
 * lokal gerechnet und live beim Ändern); ab Tablet stehen beide nebeneinander. Gesperrte
 * Gyms tragen ein Kennzeichen und bekommen keine Pflegeaktionen, zusammengeführte leiten auf ihr Ziel um. Offline aus
 * dem Spiegel; offline angelegte Gyms zeigen, wo ihre Übertragung steht. Menü der Kopfzeile (#88): „Verlauf“,
 * „Angaben ändern“ und „Melden“; auf dem Desktop steht der Verlauf als dritte Spalte daneben.
 */
@Component({
  selector: 'gp-gym-page',
  imports: [
    Button,
    EmptyState,
    EndedHomegymNotice,
    EquipmentList,
    ExecutableList,
    GymBadge,
    GymHistory,
    HeaderAction,
    Icon,
    NgTemplateOutlet,
    RouterLink,
    Skeleton,
    TabPanel,
    Tabs,
    TranslatePipe,
  ],
  template: `
    @if (gym(); as g) {
      @if (g.status !== 'merged' && g.version !== undefined) {
        <button
          *gpHeaderAction
          gpButton="icon"
          type="button"
          data-testid="gym-menu"
          [attr.aria-label]="'gyms.menu.open' | translate"
          (click)="openMenu(g)"
        >
          <gp-icon name="more-vertical" />
        </button>
      }
      <article class="page" data-testid="gym-page">
        <header class="head">
          <h2 class="name">{{ g.name }}</h2>
          @if (g.status === 'blocked') {
            <gp-gym-badge kind="blocked">{{ 'gyms.badge.blocked' | translate }}</gp-gym-badge>
          }
          @if (shared(g)) {
            <gp-gym-badge kind="shared" data-testid="gym-shared">
              {{ 'gyms.home.sharedBadge' | translate }}
            </gp-gym-badge>
          }
          <p class="sub">{{ subline(g) }}</p>
          @if (g.updatedAt) {
            <p class="updated">
              {{ 'gyms.page.updated' | translate: { when: relative(g.updatedAt) } }}
            </p>
          }
        </header>

        @if (offer() === '1') {
          <p class="notice" role="status">{{ 'gyms.page.offer' | translate }}</p>
        }
        @if (fromMirror() && offline()) {
          <p class="hint" role="note">{{ 'gyms.page.offlineMirror' | translate }}</p>
        }
        @if (g.status === 'blocked') {
          <p class="notice" role="note">{{ 'gyms.page.blocked' | translate }}</p>
        }
        @if (shared(g) && !maintain(g)) {
          <p class="hint" role="note" data-testid="gym-view-only">
            {{ 'gyms.home.viewOnly' | translate }}
          </p>
        }
        @if (g.status === 'merged') {
          <p class="notice" role="note">
            {{ 'gyms.page.merged' | translate }}
            @if (g.mergedIntoId) {
              <a [routerLink]="['/gyms', g.mergedIntoId]">{{
                'gyms.page.mergedLink' | translate
              }}</a>
            }
          </p>
        }
        @if (local(); as state) {
          <div class="notice local" role="status" data-testid="gym-local-state">
            <p>{{ localText(state) }}</p>
            @if (state.kind === 'duplicate' || state.kind === 'rejected') {
              <button gpButton="secondary" type="button" (click)="clarify(state)">
                {{ 'gyms.page.local.' + state.kind + 'Action' | translate }}
              </button>
            }
          </div>
        }

        @if (g.status !== 'merged') {
          <div class="actions" data-testid="gym-actions">
            @if (store.isHome(g)) {
              <gp-gym-badge kind="home" data-testid="gym-is-home">
                {{ 'gyms.page.isHome' | translate }}
              </gp-gym-badge>
            } @else {
              <button gpButton="primary" type="button" (click)="setHome(g)">
                <gp-icon name="home" />{{ 'gyms.page.setHome' | translate }}
              </button>
            }
            @if (ownHome(g) && g.version !== undefined) {
              <button gpButton="secondary" type="button" data-testid="gym-share" (click)="share(g)">
                <gp-icon name="share" />{{ 'gyms.home.share' | translate }}
              </button>
            }
            @if (g.providerId) {
              @if (store.isProvider(g)) {
                <gp-gym-badge kind="provider">
                  {{ 'gyms.page.providerSet' | translate: { provider: g.providerName } }}
                </gp-gym-badge>
              } @else {
                <button gpButton="secondary" type="button" (click)="setProvider(g)">
                  {{ 'gyms.page.setProvider' | translate }}
                </button>
              }
            }
            <button
              gpButton="secondary"
              type="button"
              data-testid="gym-favorite"
              [attr.aria-pressed]="store.isFavorite(g)"
              (click)="toggleFavorite(g)"
            >
              <gp-icon name="star" />{{ 'gyms.page.favorite' | translate }}
            </button>
          </div>

          <dl class="counts">
            <div>
              <dt>{{ 'gyms.page.equipmentCount' | translate }}</dt>
              <dd data-testid="gym-equipment-count">{{ equipmentItems().length }}</dd>
            </div>
            <div>
              <dt>{{ 'gyms.page.exerciseCount' | translate }}</dt>
              <dd data-testid="gym-exercise-count">{{ exerciseCount() ?? '–' }}</dd>
            </div>
          </dl>

          @if (!homegym(g) && g.version !== undefined) {
            <p class="makers" data-testid="gym-makers">
              <span>
                {{
                  makers().length > 0
                    ? ('gyms.page.makers' | translate: { names: makers().join(', ') })
                    : ('gyms.page.makersNone' | translate)
                }}
              </span>
              @if (maintain(g) && g.status === 'active') {
                <a
                  gpButton="text"
                  data-testid="gym-makers-edit"
                  [routerLink]="['/gyms', g.id, 'manufacturers']"
                  [queryParams]="{ edit: 1 }"
                >
                  {{ 'gyms.page.makersEdit' | translate }}
                </a>
              }
            </p>
          }

          @if (wide()) {
            <div class="columns" [class.three]="desktop() && g.version !== undefined">
              <section class="column" aria-labelledby="gym-equipment">
                <h3 id="gym-equipment" class="label">{{ 'gyms.page.tabEquipment' | translate }}</h3>
                <ng-container *ngTemplateOutlet="equipment" />
              </section>
              <section class="column" aria-labelledby="gym-exercises">
                <h3 id="gym-exercises" class="label">{{ 'gyms.page.tabExercises' | translate }}</h3>
                <ng-container *ngTemplateOutlet="exercises" />
              </section>
              @if (desktop() && g.version !== undefined) {
                <div class="column">
                  @defer (on idle) {
                    <gp-gym-history [gymId]="g.id" [embedded]="true" [editable]="maintain(g)" />
                  }
                </div>
              }
            </div>
          } @else {
            <gp-tabs [label]="'gyms.page.tabs' | translate" [tabs]="tabs()" [(selected)]="tab">
              <section gpTabPanel="equipment">
                <ng-container *ngTemplateOutlet="equipment" />
              </section>
              <section gpTabPanel="exercises">
                <ng-container *ngTemplateOutlet="exercises" />
              </section>
            </gp-tabs>
          }
          <ng-template #equipment>
            @if (equipmentItems().length > 0) {
              <gp-equipment-list
                [gymId]="g.id"
                [items]="equipmentItems()"
                [editable]="maintain(g)"
                [reportOnly]="editable(g) && !maintain(g)"
                [wide]="wide()"
                [homegym]="homegym(g)"
              />
            } @else {
              <gp-empty-state
                icon="location"
                [title]="'gyms.page.equipmentEmptyTitle' | translate"
                [text]="'gyms.page.equipmentEmpty' | translate"
              />
            }
            <!-- Nur bei den Geräten, damit es keine Zeile der ausführbaren Übungen verdeckt -->
            @if (maintain(g)) {
              <button
                gpButton="primary"
                type="button"
                class="fab"
                data-testid="equipment-add"
                (click)="addEquipment(g)"
              >
                <gp-icon name="plus" />{{ 'gyms.page.addEquipment' | translate }}
              </button>
            }
          </ng-template>
          <ng-template #exercises>
            <!-- Nachgeladen (#280): auf dem Smartphone im zweiten Reiter, sonst unter dem Kopf -->
            @defer (on idle) {
              <gp-executable-list
                [gymId]="g.id"
                [items]="equipmentItems()"
                [editable]="maintain(g)"
              />
            } @placeholder {
              <gp-skeleton />
            }
          </ng-template>
        }
      </article>
    } @else if (missing() && endedHere(); as ended) {
      <gp-ended-homegym-notice [ended]="ended" />
    } @else if (missing()) {
      <gp-empty-state
        icon="location"
        [title]="'gyms.page.notFoundTitle' | translate"
        [text]="'gyms.page.notFound' | translate"
      >
        <a gpButton="secondary" gpEmptyAction routerLink="/gyms">
          {{ 'gyms.page.toSearch' | translate }}
        </a>
      </gp-empty-state>
    } @else {
      <gp-skeleton />
    }
  `,
  styles: `
    .page {
      display: grid;
      gap: var(--gp-space-4);
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-1) var(--gp-space-3);
    }

    .name {
      font: var(--gp-text-title-l);
      overflow-wrap: anywhere;
    }

    .sub,
    .updated {
      flex-basis: 100%;
      color: var(--gp-color-text-secondary);
    }

    .updated {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .notice {
      color: var(--gp-color-notice-text);
    }

    .local {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
    }

    .local p {
      flex: 1;
      min-width: 14rem;
    }

    .hint {
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-3);
    }

    .makers {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .counts {
      display: flex;
      gap: var(--gp-space-6);
      margin: 0;
    }

    .counts div {
      display: grid;
    }

    .counts dt {
      order: 2;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .counts dd {
      order: 1;
      margin: 0;
      font: var(--gp-text-metric-m);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    /* Ab Tablet quer (wie bp.$large) Geräte und Übungen nebeneinander statt Reiter */
    .columns {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--gp-space-6);
    }

    /* Desktop (wie bp.$xlarge): Verlauf als dritte Spalte */
    .columns.three {
      grid-template-columns: 1fr 1fr 1fr;
    }

    .column {
      display: grid;
      align-content: start;
      gap: var(--gp-space-3);
    }

    /* Schwebend „Gerät hinzufügen“, über der Navigation */
    .fab {
      position: sticky;
      bottom: var(--gp-space-4);
      justify-self: end;
      width: fit-content;
      margin-top: var(--gp-space-3);
      margin-left: auto;
      z-index: 1;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class GymPage {
  protected readonly store = inject(GymStore);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly toast = inject(ToastService);
  private readonly conflicts = inject(ConflictChoiceService);
  private readonly localStore = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly equipment = inject(EquipmentStore);
  private readonly stock = inject(GymStockService);
  private readonly adder = inject(EquipmentAdder);
  private readonly executability = inject(ExecutabilityService);
  private readonly sheets = inject(SheetService);
  private readonly backStack = inject(BackStackService);
  private readonly homegyms = inject(HomegymShareService);
  private readonly confirm = inject(ConfirmService);

  /** Beendete Mitnutzung dieses Gyms (FA-GYM-18c): statt „nicht gefunden“ Hinweis und Kopie. */
  protected readonly endedHere = computed(
    () => this.homegyms.ended().find((item) => item.gymId === this.id()) ?? null,
  );

  /** Geräte und Übungen nebeneinander (ab Tablet quer, wie `bp.$large`). */
  protected readonly wide = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 900px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  /** Verlauf als dritte Spalte (Desktop, wie `bp.$xlarge`). */
  protected readonly desktop = toSignal(
    inject(BreakpointObserver)
      .observe('(min-width: 1200px)')
      .pipe(map((state) => state.matches)),
    { initialValue: false },
  );

  /** Routenparameter. */
  readonly id = input<string>();
  /** `?offer=1`: von „Das ist es“ beim Anlegen; bietet festes Gym und Favorit an. */
  readonly offer = input<string | undefined>();

  private readonly loaded = signal<{ id: string; gym: Gym; fromMirror: boolean } | null>(null);
  protected readonly missing = signal(false);
  protected readonly tab = signal<Tab>('equipment');
  protected readonly offline = this.connectivity.offline;

  protected homegym(gym: Gym): boolean {
    return isHomegym(gym);
  }

  /** Zugewiesene Hersteller (#135), Namen in Reihenfolge; leer ohne oder solange unbekannt. */
  protected readonly makers = signal<readonly string[]>([]);

  protected readonly fromMirror = computed(() => this.loaded()?.fromMirror ?? false);

  /** Aus dem Spiegel live (z. B. nach dem Abgleich eines offline angelegten Gyms), sonst wie geladen. */
  protected readonly gym = computed(() => {
    const loaded = this.loaded();
    if (!loaded) return null;
    return this.store.mirrored(loaded.gym.id) ?? loaded.gym;
  });

  /** Geräte des Gyms (lokal; beim Öffnen frisch vom Server). */
  protected readonly equipmentItems = computed(() => {
    const gym = this.gym();
    return gym ? this.equipment.inGym(gym.id) : [];
  });

  /** Zahl der ausführbaren Übungen (lokal nach FR-11); `null`, solange die Bibliothek lädt. */
  protected readonly exerciseCount = computed(() => {
    const gym = this.gym();
    return gym ? (this.executability.executableIn(gym.id)?.length ?? null) : null;
  });

  protected readonly local = computed(() => {
    const gym = this.gym();
    return gym ? (this.store.localStates().get(gym.id) ?? null) : null;
  });

  protected readonly tabs = computed<readonly TabOption[]>(() => [
    { id: 'equipment', label: this.text('gyms.page.tabEquipment') },
    { id: 'exercises', label: this.text('gyms.page.tabExercises') },
  ]);

  constructor() {
    effect(() => {
      const id = this.id();
      if (id) untracked(() => void this.load(id));
    });
    // Nach „Vorhandenes Gym übernehmen“ verschwindet das lokale Gym: weiter zum vorhandenen
    effect(() => {
      const loaded = this.loaded();
      const states = this.store.localStates();
      if (!loaded || loaded.gym.version !== undefined || states.has(loaded.gym.id)) return;
      if (this.store.mirrored(loaded.gym.id)) return;
      untracked(() => void this.load(loaded.gym.id));
    });
  }

  protected subline(gym: Gym): string {
    // Homegyms haben weder Anbieter noch Adresse (FA-GYM-18)
    if (isHomegym(gym))
      return this.text(isSharedWithMe(gym) ? 'gyms.home.sharedWithYou' : 'gyms.home.label');
    const provider = gym.providerName ?? this.text('gyms.independent');
    return [provider, gymAddressLine(gym)].filter(Boolean).join(' · ');
  }

  protected relative(at: string): string {
    return this.format.relative(at);
  }

  protected localText(state: LocalGymState): string {
    switch (state.kind) {
      case 'later':
        return this.text(
          state.reason === 'error.gym.banned' ? 'gyms.page.local.banned' : 'gyms.page.local.later',
          { when: this.format.relative(state.retryAt) },
        );
      case 'rejected':
        return this.text('gyms.page.local.rejected');
      default:
        return this.text(`gyms.page.local.${state.kind}`);
    }
  }

  protected editable(gym: Gym): boolean {
    return gym.status === 'active' || gym.status === undefined;
  }

  /** Pflegen erlaubt: aktiv und, bei einem mitgenutzten Homegym, mit „Mitpflegen“ (#89). */
  protected maintain(gym: Gym): boolean {
    return this.editable(gym) && canMaintainGym(gym);
  }

  protected shared(gym: Gym): boolean {
    return isSharedWithMe(gym);
  }

  protected ownHome(gym: Gym): boolean {
    return isOwnHomegym(gym);
  }

  /** Sheet `HomegymTeilen` (FA-GYM-18b). */
  protected async share(gym: Gym): Promise<void> {
    // Sheets erst beim Öffnen laden (#280), sie gehören nicht zum ersten Bild
    const { HomegymShareSheet } = await import('./homegym-share-sheet');
    await this.sheets.open<void, HomegymShareData>(HomegymShareSheet, {
      label: this.text('gyms.share.title'),
      data: { gymId: gym.id, name: gym.name },
    }).result;
  }

  /** Menü der Kopfzeile: Verlauf (nicht auf dem Desktop, dort steht er daneben), Angaben ändern, Melden. */
  protected async openMenu(gym: Gym): Promise<void> {
    const { GymMenu } = await import('./gym-menu');
    const choice = await this.sheets.open<GymMenuChoice, GymMenuData>(GymMenu, {
      label: this.text('gyms.menu.label'),
      data: {
        name: gym.name,
        editable: this.maintain(gym),
        historyShown: this.desktop(),
        home: isOwnHomegym(gym) ? 'owner' : isSharedWithMe(gym) ? 'member' : null,
      },
    }).result;
    if (choice === 'history') {
      await this.backStack.beforeNavigation();
      await this.router.navigate(['/gyms', gym.id, 'history']);
    } else if (choice === 'edit') {
      const { GymMasterSheet } = await import('./gym-master-sheet');
      const result = await this.sheets.open<GymMasterResult, Gym>(GymMasterSheet, {
        label: this.text('gyms.master.title'),
        data: gym,
      }).result;
      if (result === 'saved') this.toast.show(this.text('gyms.master.saved'));
    } else if (choice === 'share') {
      await this.share(gym);
    } else if (choice === 'delete') {
      const confirmed = await this.confirm.confirm({
        title: this.text('gyms.home.deleteTitle', { name: gym.name }),
        message: this.text('gyms.home.deleteText'),
        confirmLabel: this.text('gyms.home.deleteConfirm'),
        danger: true,
      });
      if (!confirmed) return;
      await this.store.deleteHome(gym.id);
      this.toast.show(this.text('gyms.home.deleted'));
      await this.backStack.beforeNavigation();
      await this.router.navigate(['/gyms'], { replaceUrl: true });
    } else if (choice === 'leave') {
      const confirmed = await this.confirm.confirm({
        title: this.text('gyms.home.leaveTitle', { name: gym.name }),
        message: this.text('gyms.home.leaveText'),
        confirmLabel: this.text('gyms.home.leaveConfirm'),
      });
      if (!confirmed) return;
      await this.homegyms.leave(gym.id);
      this.toast.show(this.text('gyms.home.left'));
      await this.backStack.beforeNavigation();
      await this.router.navigate(['/gyms'], { replaceUrl: true });
    } else if (choice === 'report') {
      const { AbuseReportSheet } = await import('./abuse-report-sheet');
      const result = await this.sheets.open<AbuseReportResult, AbuseReportData>(AbuseReportSheet, {
        label: this.text('gyms.report.titleGym'),
        data: { gymId: gym.id, changeId: null },
      }).result;
      if (result === 'sent') this.toast.show(this.text('gyms.report.sent'));
      else if (result === 'failed') this.toast.show(this.text('gyms.report.failed'));
    }
  }

  protected addEquipment(gym: Gym): Promise<void> {
    const areas = this.equipmentItems()
      .map((item) => item.area)
      .filter((area) => area !== null);
    return this.adder.add(gym.id, [...new Set(areas)]);
  }

  protected async setHome(gym: Gym): Promise<void> {
    await this.store.setHomeGym(gym.id);
    this.toast.show(this.text('gyms.page.homeSet', { name: gym.name }));
  }

  protected async setProvider(gym: Gym): Promise<void> {
    await this.store.setProvider(gym.providerId);
    this.toast.show(this.text('gyms.page.providerSaved', { provider: gym.providerName }));
  }

  protected async toggleFavorite(gym: Gym): Promise<void> {
    if (!(await this.store.toggleFavorite(gym.id)))
      this.toast.show(this.text('gyms.page.favoriteLimit'));
  }

  /** Dublette: Konflikt-Sheet (vorhandenes übernehmen oder trotzdem anlegen); Ablehnung: verwerfen. */
  protected async clarify(state: LocalGymState): Promise<void> {
    if (state.kind === 'rejected') {
      await this.store.resolveDuplicate(state.conflictId, 'server');
      await this.router.navigate(['/gyms'], { replaceUrl: true });
      return;
    }
    if (state.kind !== 'duplicate') return;
    const conflict = await (await this.localStore.database()).conflicts.get(state.conflictId);
    if (!conflict) return;
    const choice = await this.conflicts.choose(conflict);
    if (choice === 'server' && state.existingId)
      await this.router.navigate(['/gyms', state.existingId], { replaceUrl: true });
  }

  private async load(id: string): Promise<void> {
    this.missing.set(false);
    const result = await this.store.load(id);
    if (id !== this.id()) return;
    if (!result) {
      this.loaded.set(null);
      this.missing.set(true);
      return;
    }
    this.loaded.set({ id, ...result });
    void this.equipment.refresh(result.gym.id).catch(() => false);
    void this.executability.refresh(result.gym.id).catch(() => false);
    void this.stock
      .manufacturers(result.gym.id)
      .then((makers) => {
        if (id === this.id()) this.makers.set(makers?.assigned.map((maker) => maker.name) ?? []);
      })
      .catch(() => undefined);
    // Zusammengeführt: auf das Ziel umleiten (eigene Adresse, Zurück führt nicht zurück aufs alte)
    if (result.gym.id !== id)
      await this.router.navigate(['/gyms', result.gym.id], { replaceUrl: true });
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
