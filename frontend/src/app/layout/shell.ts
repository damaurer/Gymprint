import { BreakpointObserver } from '@angular/cdk/layout';
import { NgTemplateOutlet } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  ElementRef,
  Injector,
  afterNextRender,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import {
  NavigationCancel,
  NavigationEnd,
  NavigationError,
  RouteConfigLoadEnd,
  RouteConfigLoadStart,
  Router,
  RouterLink,
  RouterOutlet,
} from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { filter, map } from 'rxjs';

import { AccountService } from '../core/auth/account.service';
import { CoachService } from '../core/coach/coach.service';
import { ExerciseProposalService } from '../core/coach/exercise-proposal.service';
import { ProgramService } from '../core/program/program.service';
import { RivalOverviewService } from '../core/rivals/rival-overview.service';
import { RivalReactionService } from '../core/rivals/rival-reaction.service';
import { RivalService } from '../core/rivals/rival.service';
import { CoachChat } from '../features/coach/coach-chat';
import { PwaUpdateService } from '../core/pwa/pwa-update.service';
import { ShortcutService } from '../core/shortcuts/shortcut.service';
import { Icon } from '../shared/icon/icon';
import { Logo } from '../shared/logo/logo';
import { Button } from '../shared/ui/button/button';
import { Skeleton } from '../shared/ui/skeleton/skeleton';
import { CurrentGymService } from '../core/gyms/current-gym.service';
import { ToastService } from '../shared/ui/toast/toast.service';
import { MainNav, NavMode } from './main-nav';
import { pageOf } from './page';
import { ShellStateService } from './shell-state.service';
import { StatusBar } from './status-bar';
import { DeviceSettingsService } from '../core/settings/device-settings.service';

/** Schlüssel für „Aktion nötig“ an der KI-Schaltfläche bei offenem Planvorschlag (#108). */
export const PROGRAM_PROPOSAL_ACTION = 'program-proposal';

const LARGE = '(min-width: 900px)';
const XLARGE = '(min-width: 1200px)';

/**
 * App-Rahmen (#36, docs/04 §4): Kopfzeile, Statuszeile, Inhalt und Navigation in drei Formen.
 * Die Navigationsform folgt den Haltepunkten über BreakpointObserver, weil sich dort die Struktur
 * ändert (Reihenfolge, KI-Schaltfläche); alles andere regelt CSS.
 */
@Component({
  selector: 'gp-shell',
  imports: [
    Button,
    CoachChat,
    Icon,
    Logo,
    MainNav,
    NgTemplateOutlet,
    RouterLink,
    RouterOutlet,
    Skeleton,
    StatusBar,
    TranslatePipe,
  ],
  templateUrl: './shell.html',
  styleUrl: './shell.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': "'mode-' + mode()" },
})
export class Shell {
  protected readonly state = inject(ShellStateService);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly injector = inject(Injector);
  private readonly translate = inject(TranslateService);
  private readonly updates = inject(PwaUpdateService);
  private readonly toasts = inject(ToastService);
  private readonly device = inject(DeviceSettingsService);

  private readonly breakpoints = toSignal(
    inject(BreakpointObserver)
      .observe([LARGE, XLARGE])
      .pipe(map((state) => state.breakpoints)),
    { initialValue: { [LARGE]: false, [XLARGE]: false } },
  );

  protected readonly mode = computed<NavMode>(() => {
    const matches = this.breakpoints();
    if (matches[XLARGE]) return 'sidebar';
    return matches[LARGE] ? 'rail' : 'bar';
  });

  private readonly navigated = toSignal(
    this.router.events.pipe(filter((event) => event instanceof NavigationEnd)),
  );

  protected readonly page = computed(() => {
    this.navigated();
    return pageOf(this.router.routerState.snapshot.root);
  });

  protected readonly aiActive = computed(() => {
    this.navigated();
    return this.router.url.startsWith('/coach');
  });

  /** Ein Bereich wird gerade nachgeladen: Skeleton statt leerer Fläche (docs/04 §9). */
  protected readonly loading = signal(false);

  private readonly heading = viewChild.required<ElementRef<HTMLElement>>('heading');

  protected readonly account = inject(AccountService);

  constructor() {
    // Aktuelles Gym (#86): mit Zustimmung einmal beim Öffnen bestimmen, im Hintergrund (auch offline; die
    // Bestimmung wartet auf die Datenbank der Person)
    const currentGym = inject(CurrentGymService);
    this.account
      .ensureLoaded()
      .catch(() => undefined)
      .finally(() => currentGym.start());
    preloadWorkout();
    // KI-Store (#101): laufende Antwort wieder aufnehmen, Zustand der KI-Schaltfläche, Toast
    inject(CoachService).start();
    // Kontrahenten-Modus (#115): Eintrag in der Navigation nur bei eingeschaltetem Modus
    inject(RivalService).start();
    // Reaktionen (#119): Toast während des Trainings und Stand aus dem Service Worker
    inject(RivalReactionService).start();
    // Übersicht (#120): Kontrahenten laden, Punkt und Zähler „ungelesen“
    inject(RivalOverviewService).start();
    // Offene Übungsvorschläge des Trainers (#102) melden „Aktion nötig“
    inject(ExerciseProposalService);
    // Offener Planvorschlag (#108, FA-PROG-16): gelbe KI-Schaltfläche, bis entschieden ist
    const programs = inject(ProgramService);
    const coach = inject(CoachService);
    effect(() => {
      const open = programs.openProposal() !== null;
      untracked(() => {
        if (open)
          coach.requireAction(PROGRAM_PROPOSAL_ACTION, {
            reason: 'programProposal.action.reason',
            target: '/program/proposal',
          });
        else coach.resolveAction(PROGRAM_PROPOSAL_ACTION);
      });
    });
    // Neue Zeitzone vom Gerät übernommen (Reise, #92): kurzer Hinweis
    effect(() => {
      const zone = this.account.timeZoneAdopted();
      if (zone)
        untracked(() =>
          this.toasts.show(this.translate.instant('shell.timeZoneAdopted', { zone })),
        );
    });
    let first = true;
    this.router.events.pipe(takeUntilDestroyed()).subscribe((event) => {
      if (event instanceof RouteConfigLoadStart) this.loading.set(true);
      if (event instanceof RouteConfigLoadEnd) return;
      if (
        event instanceof NavigationEnd ||
        event instanceof NavigationCancel ||
        event instanceof NavigationError
      ) {
        this.loading.set(false);
      }
      // Nach einem Seitenwechsel steht der Fokus auf dem Titel, damit Screenreader dort beginnen.
      if (event instanceof NavigationEnd) {
        if (!first)
          queueMicrotask(() => this.heading().nativeElement.focus({ preventScroll: true }));
        first = false;
      }
    });

    const unregister = inject(ShortcutService).register({
      title: 'shortcuts.group.global',
      shortcuts: [
        // '?' meldet die App selbst an, damit es auch im Training gilt (registerHelpShortcut).
        { keys: '/', description: 'shortcuts.global.search', run: () => this.search() },
      ],
    });
    inject(DestroyRef).onDestroy(unregister);
  }

  protected skipToContent(event: Event): void {
    event.preventDefault();
    this.document.getElementById('main')?.focus();
  }

  /** „Neu laden“ in der Statuszeile: neue Version erst nach Sicherung der Warteschlange (#38). */
  protected async applyUpdate(): Promise<void> {
    if (!(await this.updates.activate()) && this.state.updateAvailable()) {
      this.toasts.show(this.translate.instant('pwa.update.blocked'));
    }
  }

  /** Antippen der Statuszeile: Details zum Abgleich (#50), Sheet und Inhalt erst bei Bedarf geladen. */
  protected async openSyncDetails(): Promise<void> {
    const [{ SheetService }, { SyncDetails }] = await Promise.all([
      import('../shared/ui/sheet/sheet.service'),
      import('./sync-details'),
    ]);
    await this.injector.get(SheetService).open<void>(SyncDetails, {
      label: this.translate.instant('shell.sync.title'),
    }).result;
  }

  /**
   * Langes Drücken der KI-Schaltfläche (docs/04 §4.1, Benutzerhandbuch 7.1, #114): Chat öffnen (auf dem Desktop das
   * Seitenpanel) und sofort die Aufnahme starten, mit Vibration. Offline oder bei ausgeschaltetem Trainer zeigt der
   * Chat seinen Hinweis statt aufzunehmen.
   */
  protected onAiLongPress(): void {
    this.device.vibrate(50);
    this.state.dictationRequested.set(true);
    if (this.mode() === 'sidebar' && !this.aiActive()) this.state.aiPanelOpen.set(true);
    else void this.router.navigateByUrl('/coach');
  }

  /** Seitenpanel des KI-Trainers auf dem Desktop auf- und zuklappen (Zustand je Gerät). */
  protected togglePanel(): void {
    this.state.aiPanelOpen.update((open) => !open);
  }

  /** '/' setzt den Fokus in die Suche der Seite, sonst in die Übungsbibliothek. */
  private search(): void {
    const field = this.document.querySelector<HTMLElement>(
      'main [data-gp-search], main input[type="search"]',
    );
    if (field) field.focus();
    else void this.router.navigateByUrl('/exercises');
  }
}

/**
 * Lädt das Training nach dem Login im Hintergrund vor (docs/04 §9), damit es auch ohne Netz sofort startet: wenn der
 * Browser untätig ist, sonst nach kurzer Pause. Der Service Worker hält die Dateien danach offline bereit.
 */
function preloadWorkout(): void {
  const load = () => void import('../features/workout/workout').catch(() => undefined);
  afterNextRender(() => {
    if (typeof requestIdleCallback === 'function') requestIdleCallback(load, { timeout: 5000 });
    else setTimeout(load, 2000);
  });
}
