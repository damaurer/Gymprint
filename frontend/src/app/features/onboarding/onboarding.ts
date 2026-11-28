import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  CONSENT_CHIPS,
  ENOUGH_CHIP,
  type OnboardingChip,
  type OnboardingFieldName,
  type OnboardingMessage,
  fieldText,
  recognized,
  understoodText,
} from '../../core/onboarding/onboarding';
import { ONBOARDING_MAX_TEXT, OnboardingService } from '../../core/onboarding/onboarding.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ProfileService } from '../../core/profile/profile.service';
import { ProgramService } from '../../core/program/program.service';
import { Icon } from '../../shared/icon/icon';
import { MarkdownView } from '../../shared/markdown/markdown-view';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Chip } from '../../shared/ui/chip/chip';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Input } from '../../shared/ui/form/field';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { Menu, MenuItemCheckbox, MenuTrigger } from '../../shared/ui/menu/menu';
import { VoiceInput, VoiceInputStatus } from '../../shared/voice-input/voice-input';
import { LocaleService } from '../../core/i18n/locale.service';
import { ShortcutService } from '../../core/shortcuts/shortcut.service';
import { DictationContext } from '../../core/voice/dictation.service';
import { ReadAloudService } from '../../core/voice/read-aloud.service';
import { VoiceLanguage } from '../../core/voice/voice-protocol';
import { type FieldSheetResult, OnboardingFieldSheet } from './field-sheet';
import { OnboardingSummary } from './summary-card';

/**
 * Screen `Erstgespraech` (#112, docs/04 §5.14, Benutzerhandbuch 2.4): zielgerichteter Chat zum ersten Plan mit
 * Fortschritt in Worten, Antwortvorschlägen als großen Chips, „Verstanden: …“ nach jeder Antwort (Antippen öffnet die
 * Korrektur), Einwilligungskarte, „Reicht so“ und der Zusammenfassung. Ab Tablet rechts die Spalte „Was ich bisher
 * weiß“. Offline oder bei ausgeschaltetem Trainer ist das Gespräch gesperrt und die Seite bietet das Formular an.
 */
@Component({
  selector: 'gp-onboarding',
  imports: [
    Button,
    Card,
    Chip,
    EmptyState,
    Icon,
    Input,
    MarkdownView,
    Menu,
    MenuItemCheckbox,
    MenuTrigger,
    OnboardingSummary,
    RouterLink,
    TranslatePipe,
    VoiceInput,
    VoiceInputStatus,
  ],
  templateUrl: './onboarding.html',
  styleUrl: './onboarding.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OnboardingPage {
  protected readonly onboarding = inject(OnboardingService);
  protected readonly online = inject(ConnectivityService).online;
  private readonly profiles = inject(ProfileService);
  private readonly programs = inject(ProgramService);
  private readonly sheets = inject(SheetService);
  private readonly confirms = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  /** „Antworten vorlesen“ (FA-ONB-17, #114). */
  protected readonly readAloud = inject(ReadAloudService);
  private readonly language = inject(LocaleService).language;

  protected readonly maxLength = ONBOARDING_MAX_TEXT;
  protected readonly draft = signal('');
  protected readonly announcement = signal('');
  private readonly field = viewChild<ElementRef<HTMLTextAreaElement>>('field');
  private readonly end = viewChild<ElementRef<HTMLElement>>('end');
  private readonly mic = viewChild<VoiceInput>('mic');
  private readonly speechLanguage = computed<VoiceLanguage>(() =>
    this.language() === 'en' ? 'en' : 'de',
  );
  /** Anfangskontext der Spracheingabe: Ziele, Muskelgruppen, Equipment, Wochentage (#114, im Prompt enthalten). */
  protected readonly dictationContext = computed<DictationContext>(() => ({
    language: this.speechLanguage(),
    terms: [],
  }));

  protected readonly state = this.onboarding.state;
  protected readonly messages = this.onboarding.messages;
  protected readonly locked = computed(() => !this.onboarding.available());
  protected readonly status = computed(() => this.state()?.status ?? null);
  protected readonly pending = computed(() => this.state()?.pending ?? null);
  /** Einwilligungskarte statt der Chips, solange der Server „Einwilligung nötig“ meldet. */
  protected readonly consentCard = computed(
    () =>
      this.status() === 'running' && this.pending()?.kind === 'consent' && !this.onboarding.busy(),
  );
  /** Antwortvorschläge; „Reicht so“ ist immer dabei, solange das Gespräch läuft. */
  protected readonly chips = computed<OnboardingChip[]>(() => {
    if (this.status() !== 'running' || this.onboarding.busy() || this.consentCard()) return [];
    const chips = (this.pending()?.chips ?? []).filter(
      (chip) => !CONSENT_CHIPS.includes(chip.value),
    );
    if (!chips.some((chip) => chip.value === ENOUGH_CHIP))
      chips.push({ label: this.t('onboarding.chat.enough'), value: ENOUGH_CHIP });
    return chips;
  });
  protected readonly progress = computed(() => {
    const state = this.state();
    if (!state) return '';
    if (state.status === 'summary') return this.t('onboarding.progress.summary');
    if (state.status === 'confirmed') return this.t('onboarding.progress.done');
    if (state.remaining <= 0) return this.t('onboarding.progress.almost');
    return this.t(state.remaining === 1 ? 'onboarding.progress.one' : 'onboarding.progress.many', {
      count: state.remaining,
    });
  });
  protected readonly known = computed(() =>
    recognized(this.state()).map((entry) => ({
      field: entry.field,
      text: fieldText(entry.field, entry.value, this.tr),
      uncertain: entry.status === 'uncertain',
      assumed: entry.status === 'assumed',
    })),
  );
  protected readonly canSubmit = computed(
    () =>
      !this.locked() &&
      !this.onboarding.busy() &&
      this.draft().trim().length > 0 &&
      (this.onboarding.open() || this.state()?.proposalId !== null),
  );
  /**
   * Nach der Bestätigung: Zustand des ersten Vorschlags (#108) im Spiegel. Noch nicht gespiegelt gilt als „wird
   * erstellt“; fehlgeschlagen und schon entschieden (angenommen, abgelehnt, abgelaufen) zeigen nicht mehr „fertig“.
   */
  protected readonly proposal = computed<'generating' | 'open' | 'failed' | 'decided' | null>(
    () => {
      const id = this.state()?.proposalId;
      if (!id) return null;
      const status = this.programs.proposalById(id)?.status ?? 'generating';
      return status === 'generating' || status === 'open' || status === 'failed'
        ? status
        : 'decided';
    },
  );

  private readonly tr = (key: string, params?: Record<string, unknown>) => this.t(key, params);

  constructor() {
    // Öffnen: offenes Gespräch fortsetzen (auch von einem anderen Gerät) oder neu beginnen
    let opened = false;
    effect(() => {
      if (this.locked() || opened) return;
      opened = true;
      untracked(() => void this.onboarding.start());
    });
    // Mitscrollen, Ansage und Vorlesen der fertigen Antwort (nur, was hier entstanden ist, #114)
    let previous: string | null = null;
    let streamed: string | null = null;
    effect(() => {
      const messages = this.messages();
      const last = messages.at(-1);
      untracked(() => {
        queueMicrotask(() => this.end()?.nativeElement.scrollIntoView?.({ block: 'end' }));
        if (last?.role === 'assistant' && last.status === 'streaming') streamed = last.id;
        if (last && last.role === 'assistant' && last.status === 'done' && last.id !== previous) {
          previous = last.id;
          this.announcement.set(last.content);
          if (streamed === last.id) this.readAloud.read(last.content, this.speechLanguage());
        }
      });
    });
    // Spracheingabe per Tastatur (Klärung #23 Punkt 8): M außerhalb von Textfeldern, Strg+M überall
    const toggleMic = () => this.mic()?.toggle();
    const unregister = inject(ShortcutService).register({
      title: 'shortcuts.group.onboarding',
      shortcuts: [
        { keys: 'm', description: 'shortcuts.onboarding.mic', run: toggleMic },
        { keys: 'Ctrl+m', description: 'shortcuts.onboarding.mic', run: toggleMic, inInputs: true },
      ],
    });
    inject(DestroyRef).onDestroy(() => {
      unregister();
      this.readAloud.stop();
      this.onboarding.dismissNotice();
    });
  }

  /** „Verstanden: …“ unter einer Antwort der Person. */
  protected understood(message: OnboardingMessage): string {
    const fields = this.onboarding.understood()[message.id];
    if (!fields?.length) return '';
    return understoodText(this.state(), fields, this.tr);
  }

  protected async correctUnderstood(message: OnboardingMessage): Promise<void> {
    const fields = this.onboarding.understood()[message.id] ?? [];
    if (fields.length) await this.edit(fields[0]);
  }

  protected onInput(event: Event): void {
    const field = event.target as HTMLTextAreaElement;
    this.draft.set(field.value);
    field.style.height = 'auto';
    if (field.scrollHeight) field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
    // Eine neue Eingabe stoppt das Vorlesen
    this.readAloud.stop();
  }

  /** Erkannter Text der Spracheingabe: ans Eingabefeld anhängen, nie senden (FA-AI-12, FA-ONB-02). */
  protected insert(text: string): void {
    const current = this.draft();
    const next = (current.trim() ? `${current.trimEnd()} ${text}` : text).slice(0, this.maxLength);
    this.draft.set(next);
    const field = this.field()?.nativeElement;
    if (field) {
      field.value = next;
      field.style.height = 'auto';
      if (field.scrollHeight) field.style.height = `${Math.min(field.scrollHeight, 160)}px`;
      field.focus();
      field.setSelectionRange(next.length, next.length);
    }
  }

  /** Enter sendet, Umschalt+Enter macht eine neue Zeile. */
  protected onKeydown(event: KeyboardEvent): void {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    void this.submit();
  }

  protected async submit(event?: Event): Promise<void> {
    event?.preventDefault();
    if (!this.canSubmit()) return;
    this.readAloud.stop();
    if (await this.onboarding.send(this.draft())) {
      this.draft.set('');
      const field = this.field()?.nativeElement;
      if (field) {
        field.value = '';
        field.style.height = 'auto';
        field.focus();
      }
    }
  }

  protected chip(chip: OnboardingChip): void {
    this.readAloud.stop();
    void this.onboarding.send(chip.label, chip.value);
  }

  protected consent(granted: boolean): void {
    void this.onboarding.consent(granted);
  }

  /** Korrektur eines Felds im Bottom Sheet (Zusammenfassung, „Verstanden: …“, Spalte „Was ich bisher weiß“). */
  protected async edit(field: OnboardingFieldName): Promise<void> {
    const entry = this.state()?.fields.find((candidate) => candidate.field === field);
    const result = await this.sheets.open<FieldSheetResult>(OnboardingFieldSheet, {
      label: this.t(`onboarding.field.${field}`),
      data: {
        field,
        value: entry?.value ?? null,
        health: this.profiles.healthConsent() || this.state()?.consent === 'granted',
      },
    }).result;
    if (result) await this.onboarding.correct(field, result.value);
  }

  protected async confirm(): Promise<void> {
    await this.onboarding.confirm();
  }

  protected async cancel(): Promise<void> {
    const leave = await this.confirms.confirm({
      title: this.t('onboarding.cancel.title'),
      message: this.t('onboarding.cancel.message'),
      confirmLabel: this.t('onboarding.cancel.confirm'),
      danger: true,
    });
    if (leave) await this.onboarding.cancel();
  }

  protected restart(): void {
    void this.onboarding.start();
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
