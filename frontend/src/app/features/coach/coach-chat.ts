import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  COACH_MAX_TEXT,
  CoachService,
  type CoachAction,
  type CoachMessage,
  type CoachNotice,
} from '../../core/coach/coach.service';
import { BILLING_REASONS, BILLING_ROUTE } from '../../core/billing/billing';
import { ExerciseProposalService } from '../../core/coach/exercise-proposal.service';
import { FormatService } from '../../core/format/format.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { ShellStateService } from '../../layout/shell-state.service';
import { Icon } from '../../shared/icon/icon';
import { IconName } from '../../shared/icon/icon-names';
import { MarkdownView } from '../../shared/markdown/markdown-view';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { Input } from '../../shared/ui/form/field';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Menu, MenuItem, MenuItemCheckbox, MenuTrigger } from '../../shared/ui/menu/menu';
import { VoiceInput, VoiceInputStatus } from '../../shared/voice-input/voice-input';
import { LocaleService } from '../../core/i18n/locale.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { PlanService } from '../../core/plans/plan.service';
import { ShortcutService } from '../../core/shortcuts/shortcut.service';
import { DictationContext } from '../../core/voice/dictation.service';
import { ReadAloudService } from '../../core/voice/read-aloud.service';
import { VoiceLanguage } from '../../core/voice/voice-protocol';
import { CoachDebugService } from '../../core/coach/coach-debug.service';
import { CoachDebugView } from './coach-debug';
import { PlanPhotoService } from '../../core/coach/plan-photo.service';
import { BackStackService } from '../../core/navigation/back-stack.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ExerciseProposalCard } from './exercise-proposal-card';
import { EquipmentPhotoAnswer } from './equipment-photo-answer';
import { PHOTO_MAX_FILES } from '../../core/gyms/equipment-photo';

/** Schnellaktionen bei leerem Verlauf (FA-AI-11); jede schickt einen festen, übersetzten Text. */
export const QUICK_ACTIONS = ['analyzePlan', 'tip', 'recovery', 'newPlan'] as const;

/**
 * Ziele der Chips (FA-AI-07): Werkzeug → Route. „Trainingsplan erstellt“ öffnet den Plan; spätere Aufgaben ergänzen
 * hier ihre Ziele.
 */
export const ACTION_TARGETS: Readonly<Record<string, (action: CoachAction) => string | null>> = {
  generate_workout_plan: (action) => (action.planId ? `/plans/${action.planId}` : null),
  // Websuche (#102): „in der Bibliothek gefunden“ öffnet die Bibliothek; den Vorschlag zeigt die Karte darunter
  search_exercise_web: (action) => (action.outcome === 'exists' ? '/exercises' : null),
  add_exercise_to_plan: (action) => (action.planId ? `/plans/${action.planId}` : null),
  // Programm (#106): gelesen öffnet das Programm, die Variante für heute die Startseite mit „Heute fällig“
  get_active_program: () => '/program',
  adapt_today_workout: (action) => (action.outcome === 'created' ? '/' : null),
  // Programmvorschlag (#107): angefordert öffnet das Programm mit „Wird erstellt …“
  request_program_proposal: () => '/program/proposal',
};

/** Gründe aus `error_key` des Servers mit eigenem Text (AgentRunService, AiUnavailableException.Reason). */
const KNOWN_FAILURES: readonly string[] = [
  'cancelled',
  'timeout',
  'interrupted',
  'provider_failing',
  'provider_blocked',
  'not_configured',
  'not_anonymized',
];
/** Gründe, die denselben Text wie ein anderer zeigen. */
const FAILURE_ALIASES: Readonly<Record<string, string>> = {
  globally_disabled: 'provider_blocked',
  user_disabled: 'provider_blocked',
};

/**
 * Chat des KI-Trainers (#101, docs/04 §5.11): Verlauf, Chips, Schnellaktionen, Eingabe und gesperrte Zustände. Die
 * Seite `/coach` und das Seitenpanel auf dem Desktop teilen den {@link CoachService}.
 */
@Component({
  selector: 'gp-coach-chat',
  imports: [
    Button,
    CoachDebugView,
    EmptyState,
    EquipmentPhotoAnswer,
    ExerciseProposalCard,
    Icon,
    Input,
    MarkdownView,
    Menu,
    MenuItem,
    MenuItemCheckbox,
    MenuTrigger,
    RouterLink,
    TranslatePipe,
    VoiceInput,
    VoiceInputStatus,
  ],
  templateUrl: './coach-chat.html',
  styleUrl: './coach-chat.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class]': "'variant-' + variant()" },
})
export class CoachChat {
  /** `page` unter `/coach`, `panel` rechts neben jedem Bildschirm (Desktop). */
  readonly variant = input<'page' | 'panel'>('page');
  readonly closePanel = output<void>();

  protected readonly coach = inject(CoachService);
  /** Debug-Ansicht für Administratoren bei Freigabe (#103); für alle anderen fehlen Menüpunkt und Bereiche. */
  protected readonly debug = inject(CoachDebugService);
  protected readonly online = inject(ConnectivityService).online;
  protected readonly aiEnabled = inject(SettingsService).aiEnabled;
  private readonly shell = inject(ShellStateService);
  protected readonly aiState = this.shell.aiState;
  protected readonly billingRoute = BILLING_ROUTE;
  private readonly proposals = inject(ExerciseProposalService);
  private readonly confirms = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly format = inject(FormatService);
  private readonly document = inject(DOCUMENT);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  private readonly destroyRef = inject(DestroyRef);
  /** „Antworten vorlesen“ (FA-ONB-17, #114). */
  protected readonly readAloud = inject(ReadAloudService);
  private readonly plans = inject(PlanService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly language = inject(LocaleService).language;
  /** Trainingsplan vom Foto (ADR 0122): nur mit eingeschalteter KI. */
  protected readonly planPhoto = inject(PlanPhotoService);
  private readonly sheets = inject(SheetService);
  private readonly toast = inject(ToastService);
  private readonly backStack = inject(BackStackService);
  private readonly router = inject(Router);

  protected readonly quickActions = QUICK_ACTIONS;
  protected readonly maxLength = COACH_MAX_TEXT;
  protected readonly draft = signal('');
  /** Ansage für Screenreader: Beginn und fertige Antwort, nicht jedes Token. */
  protected readonly announcement = signal('');

  private readonly field = viewChild<ElementRef<HTMLTextAreaElement>>('field');
  private readonly mic = viewChild<VoiceInput>('mic');
  private readonly end = viewChild<ElementRef<HTMLElement>>('end');
  /** Das Ende des Verlaufs ist sichtbar: neue Teile scrollen mit. */
  private stick = true;

  protected readonly messages = this.coach.messages;
  /**
   * Gerätefotos dieses Chats (ADR 0123): nur auf dem Gerät und nur solange der Chat offen ist, nicht im Verlauf des
   * Servers; jede Karte erkennt ihr Foto selbst und fragt nach dem aktiven Gym.
   */
  protected readonly photoCards = signal<readonly { readonly id: number; readonly photo: Blob }[]>(
    [],
  );
  private nextCard = 0;
  protected readonly empty = computed(
    () => this.coach.loaded() && this.messages().length === 0 && this.photoCards().length === 0,
  );
  /** Eingabe ersetzt durch einen Hinweis (FA-AI-14, FA-AI-15). */
  protected readonly locked = computed<'offline' | 'disabled' | null>(() =>
    !this.aiEnabled() ? 'disabled' : !this.online() ? 'offline' : null,
  );
  protected readonly lastId = computed(() => this.messages().at(-1)?.id ?? null);
  protected readonly canSubmit = computed(
    () => this.coach.canSend() && this.draft().trim().length > 0,
  );

  protected readonly statusText = computed(() => {
    if (this.locked() === 'offline') return 'coach.status.offline';
    if (this.locked() === 'disabled') return 'coach.status.disabled';
    return `coach.status.${this.coach.status()}`;
  });
  protected readonly position = computed(() => this.coach.run()?.position ?? 0);

  private readonly speechLanguage = computed<VoiceLanguage>(() =>
    this.language() === 'en' ? 'en' : 'de',
  );
  /** Anfangskontext der Spracheingabe: Übungen der eigenen, nicht archivierten Pläne (#114). */
  protected readonly dictationContext = computed<DictationContext>(() => {
    const language = this.speechLanguage();
    const ids = new Set(
      (this.plans.plans() ?? [])
        .filter((plan) => !plan.archived)
        .flatMap((plan) => plan.exercises.map((exercise) => exercise.exerciseId)),
    );
    const terms = (this.library.exercises() ?? [])
      .filter((exercise) => ids.has(exercise.id))
      .map((exercise) => (language === 'en' ? exercise.nameEn : exercise.nameDe));
    return { language, terms };
  });

  constructor() {
    const detach = this.coach.attachView();
    this.destroyRef.onDestroy(detach);

    // Live-Bereich: „Der Trainer schreibt …“ zu Beginn, die ganze Antwort am Ende
    let previous: string | null = null;
    let watched: string | null = null;
    effect(() => {
      const run = this.coach.run();
      const phase = run?.phase ?? null;
      if (phase === previous) return;
      previous = phase;
      untracked(() => {
        if ((phase === 'queued' || phase === 'running') && run) watched = run.runId;
        if (phase === 'running')
          this.announcement.set(this.translate.instant('coach.live.writing'));
        else if (phase === 'done' && run) {
          this.announcement.set(run.content);
          // Vorlesen nur, was dieser Chat entstehen sah, und nur die fertige Antwort
          if (run.content && watched === run.runId)
            this.readAloud.read(run.content, this.speechLanguage());
        } else if (phase === 'error' && run)
          this.announcement.set(this.translate.instant(this.errorText(run.errorKey)));
      });
    });

    // Mitscrollen, solange das Ende des Verlaufs sichtbar ist
    effect(() => {
      this.messages();
      untracked(() => {
        if (this.stick)
          queueMicrotask(() => this.end()?.nativeElement.scrollIntoView?.({ block: 'end' }));
      });
    });

    // Langes Drücken der KI-Schaltfläche (#114): Aufnahme sofort starten; gesperrt zeigt der Chat seinen Hinweis
    effect(() => {
      const requested = this.shell.dictationRequested();
      const mic = this.mic();
      const locked = this.locked();
      // Erst entscheiden, wenn bekannt ist, ob es ein Mikrofon gibt (Stand des Sprachpakets)
      if (!requested || (!locked && (!mic || !mic.settled()))) return;
      untracked(() => {
        this.shell.dictationRequested.set(false);
        if (!locked) mic?.start();
      });
    });

    // Spracheingabe per Tastatur (Klärung #23 Punkt 8): M außerhalb von Textfeldern, Strg+M überall
    const toggleMic = () => this.mic()?.toggle();
    const unregister = inject(ShortcutService).register('coach', { mic: toggleMic });
    this.destroyRef.onDestroy(() => {
      unregister();
      this.readAloud.stop();
    });

    afterNextRender(() => {
      const view = this.document.defaultView;
      const end = this.end()?.nativeElement;
      if (end && view && 'IntersectionObserver' in view) {
        const observer = new IntersectionObserver((entries) => {
          this.stick = entries.some((entry) => entry.isIntersecting);
        });
        observer.observe(end);
        this.destroyRef.onDestroy(() => observer.disconnect());
      }
      // Eingabe über der Tastatur: Abstand aus dem sichtbaren Fensterausschnitt (docs/04 §5.11)
      const viewport = view?.visualViewport;
      if (viewport && view) {
        const update = () => {
          const inset = Math.max(0, view.innerHeight - viewport.height - viewport.offsetTop);
          this.host.nativeElement.style.setProperty(
            '--gp-keyboard-inset',
            `${Math.round(inset)}px`,
          );
        };
        viewport.addEventListener('resize', update);
        viewport.addEventListener('scroll', update);
        this.destroyRef.onDestroy(() => {
          viewport.removeEventListener('resize', update);
          viewport.removeEventListener('scroll', update);
        });
        update();
      }
    });
  }

  protected onInput(event: Event): void {
    const field = event.target as HTMLTextAreaElement;
    this.draft.set(field.value);
    this.grow(field);
    // Eine neue Eingabe stoppt das Vorlesen
    this.readAloud.stop();
  }

  /** Erkannter Text der Spracheingabe: ans Eingabefeld anhängen, nie senden (FA-AI-12). */
  protected insert(text: string): void {
    const current = this.draft();
    const next = (current.trim() ? `${current.trimEnd()} ${text}` : text).slice(0, this.maxLength);
    this.draft.set(next);
    const field = this.field()?.nativeElement;
    if (field) {
      field.value = next;
      this.grow(field);
      field.focus();
      field.setSelectionRange(next.length, next.length);
    }
  }

  /** Enter sendet, Umschalt+Enter macht eine neue Zeile (Klärung #23 Punkt 8). */
  protected onKeydown(event: KeyboardEvent): void {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    void this.submit();
  }

  protected async submit(event?: Event): Promise<void> {
    event?.preventDefault();
    if (!this.canSubmit()) return;
    const text = this.draft();
    this.stick = true;
    this.readAloud.stop();
    if (await this.coach.send(text)) {
      this.draft.set('');
      const field = this.field()?.nativeElement;
      if (field) {
        field.value = '';
        this.grow(field);
        // Fokus bleibt im Eingabefeld
        field.focus();
      }
    }
  }

  protected async quick(action: (typeof QUICK_ACTIONS)[number]): Promise<void> {
    this.stick = true;
    await this.coach.send(this.translate.instant(`coach.quick.${action}.prompt`));
  }

  /**
   * „Plan vom Foto“ (ADR 0122): Sheet erst beim Öffnen laden; nach dem Übernehmen der einzige Plan bzw. die Planliste.
   */
  protected async planFromPhoto(): Promise<void> {
    const { PlanPhotoSheet } = await import('./plan-photo-sheet');
    const ids = await this.sheets.open<string[]>(PlanPhotoSheet, {
      label: this.translate.instant('planPhoto.title'),
    }).result;
    if (!ids?.length) return;
    this.toast.show(
      ids.length === 1
        ? this.translate.instant('planPhoto.adoptedOne')
        : this.translate.instant('planPhoto.adopted', { count: ids.length }),
    );
    await this.backStack.beforeNavigation();
    await this.router.navigate(ids.length === 1 ? ['/plans', ids[0]] : ['/plans']);
  }

  /** Gewählte Gerätefotos als Karten an den Chat hängen (höchstens {@link PHOTO_MAX_FILES} auf einmal). */
  protected devicePhotos(event: Event): void {
    const field = event.target as HTMLInputElement;
    const files = [...(field.files ?? [])].slice(0, PHOTO_MAX_FILES);
    field.value = '';
    if (files.length === 0) return;
    this.stick = true;
    this.readAloud.stop();
    this.photoCards.update((cards) => [
      ...cards,
      ...files.map((photo) => ({ id: this.nextCard++, photo })),
    ]);
  }

  /** Kachel „Gerät erklären lassen“: Kamera bzw. Auswahl des Systems öffnen. */
  protected deviceTile(): void {
    this.host.nativeElement
      .querySelector<HTMLInputElement>('[data-testid="coach-device-camera-input"]')
      ?.click();
  }

  protected async clear(): Promise<void> {
    const confirmed = await this.confirms.confirm({
      title: this.translate.instant('coach.clear.title'),
      message: this.translate.instant('coach.clear.message'),
      confirmLabel: this.translate.instant('coach.clear.confirm'),
      danger: true,
    });
    if (confirmed) await this.coach.clear();
  }

  protected retry(message: CoachMessage): void {
    this.stick = true;
    void this.coach.retry(message.id);
  }

  protected actionLabel(action: CoachAction): string {
    if (action.label) return action.label;
    if (action.outcome) {
      const specific = `coach.tool.${action.name}_${action.outcome}`;
      const text = this.translate.instant(specific);
      if (text !== specific) return text;
    }
    const key = `coach.tool.${action.name}`;
    const text = this.translate.instant(key);
    return text === key ? this.translate.instant('coach.tool.unknown') : text;
  }

  /** Vorschauen des Trainers zu einer Antwort (#102). */
  protected proposalsOf(messageId: string) {
    return this.proposals.byMessage().get(messageId) ?? [];
  }

  protected actionTarget(action: CoachAction): string | null {
    return action.state === 'success' ? (ACTION_TARGETS[action.name]?.(action) ?? null) : null;
  }

  protected actionIcon(action: CoachAction): IconName {
    return action.state === 'error' ? 'alert' : action.state === 'success' ? 'check' : 'sparkle';
  }

  protected errorText(errorKey: string | null): string {
    const key = errorKey ?? '';
    if (FAILURE_ALIASES[key]) return `coach.failure.${FAILURE_ALIASES[key]}`;
    return `coach.failure.${KNOWN_FAILURES.includes(key) ? key : 'provider_error'}`;
  }

  protected noticeText(notice: CoachNotice): string {
    if (notice.kind === 'unavailable') {
      return this.billingNotice(notice)
        ? `coach.notice.${notice.reason}`
        : 'coach.notice.unavailable';
    }
    return `coach.notice.${notice.kind}`;
  }

  /** Gesperrt wegen der Abrechnung (#255): Hinweis mit Weg zu Einstellungen → Verbrauch. */
  protected billingNotice(notice: CoachNotice): boolean {
    return (
      notice.kind === 'unavailable' && !!notice.reason && BILLING_REASONS.includes(notice.reason)
    );
  }

  protected resetAt(notice: CoachNotice): string {
    if (notice.kind !== 'quota' || !notice.resetAt) return '';
    return `${this.format.date(notice.resetAt, 'short')}, ${this.format.date(notice.resetAt, 'time')}`;
  }

  /** Mehrzeiliges Feld wächst mit, höchstens etwa sechs Zeilen (Rest per Bildlauf). */
  private grow(field: HTMLTextAreaElement): void {
    field.style.height = 'auto';
    if (field.scrollHeight) field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
  }
}
