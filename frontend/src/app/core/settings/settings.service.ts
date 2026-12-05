import { Injectable, Injector, computed, effect, inject, untracked } from '@angular/core';

import { AccountService } from '../auth/account.service';
import { WeightUnit } from '../format/weight';
import { Language } from '../i18n/i18n.config';
import { LocalChangeError, LocalStore } from '../offline/local-store.service';
import { ShortcutService } from '../shortcuts/shortcut.service';
import {
  DEFAULT_WEEK_START,
  PreferencesService,
  ThemeChoice,
  WeekStart,
} from '../preferences/preferences.service';

/** Name der Entität im Sync-Protokoll und der lokalen Tabelle (`UserSettingsSyncHandler.ENTITY`). */
export const SETTINGS_ENTITY = 'settings';

/** Dauer von „Rückgängig“ nach einer Erfassung in Sekunden (FA-LOG-03). */
export const UNDO_SECONDS = [5, 10, 20] as const;
export type UndoSeconds = (typeof UNDO_SECONDS)[number];

/**
 * Einstellungen der Person (#51, docs/02 §3.3), auf allen Geräten gleich (FA-SET-05). `null` heißt
 * „nicht gewählt“: Dann gilt der Standard bzw. bei Design und Sprache die Einstellung des Geräts.
 */
export interface UserSettings {
  readonly weightUnit: WeightUnit | null;
  readonly theme: ThemeChoice | null;
  readonly language: Language | null;
  readonly reduceMotion: boolean | null;
  readonly weekStart: WeekStart | null;
  /** KI-Trainer verwenden (FA-AI-14). */
  readonly aiEnabled: boolean | null;
  /** Anstrengung je Satz erfassen (FA-LOG-04). */
  readonly logEffort: boolean | null;
  /** Notiz je Satz erfassen (FA-LOG-04). */
  readonly logNote: boolean | null;
  readonly undoSeconds: UndoSeconds | null;
  /** An Trainingstagen erinnern (FA-NOTI-01, #92). */
  readonly reminderEnabled: boolean | null;
  /** Ortszeit `HH:mm` in der Zeitzone des Profils (FA-NOTI-03). */
  readonly reminderTime: string | null;
  /** Wochentage als Bitmaske: Bit 0 = Montag bis Bit 6 = Sonntag. */
  readonly reminderDays: number | null;
  /** „Neuer Planvorschlag“ (#108). */
  readonly notifyPlanProposal: boolean | null;
  /** „Vorschlag läuft bald ab“ (#109). */
  readonly notifyProposalExpiring: boolean | null;
  /** „KI-Antwort fertig“ (#98). */
  readonly notifyCoachAnswer: boolean | null;
  /** Kürzel aus einer einzelnen Taste wie `/`, `?`, `N` zulassen (#127, WCAG 2.1.4). */
  readonly singleKeyShortcuts: boolean | null;
}

export const SETTINGS_DEFAULTS = {
  weekStart: DEFAULT_WEEK_START,
  aiEnabled: true,
  logEffort: false,
  logNote: false,
  undoSeconds: 10 as UndoSeconds,
  reminderEnabled: false,
  reminderTime: '18:00',
  /** Montag, Mittwoch und Freitag wie auf dem Server (`UserSettings.DEFAULT_REMINDER_DAYS`). */
  reminderDays: 0b0010101,
  notify: true,
  singleKeyShortcuts: true,
} as const;

/** ISO-Wochentage (1 = Montag) aus der Bitmaske. */
export function daysFromMask(mask: number): (1 | 2 | 3 | 4 | 5 | 6 | 7)[] {
  return ([1, 2, 3, 4, 5, 6, 7] as const).filter((day) => (mask & (1 << (day - 1))) !== 0);
}

/** Bitmaske aus ISO-Wochentagen. */
export function maskFromDays(days: readonly number[]): number {
  return days.reduce((mask, day) => (day >= 1 && day <= 7 ? mask | (1 << (day - 1)) : mask), 0);
}

/**
 * Pilot der Offline-Kette (#51, ADR 0026): Einstellungen lesen aus der lokalen Datenbank, schreiben über
 * `LocalStore.write` in die Warteschlange; der `SyncService` bringt sie auf die anderen Geräte. Darstellung
 * (Sprache, Einheit, Design, Bewegung, Wochenbeginn) reicht der Dienst an den `PreferencesService` weiter.
 */
@Injectable({ providedIn: 'root' })
export class SettingsService {
  private readonly store = inject(LocalStore);
  private readonly account = inject(AccountService);
  private readonly preferences = inject(PreferencesService);
  private readonly shortcuts = inject(ShortcutService);
  private readonly injector = inject(Injector);
  /** Änderungen nacheinander, damit aus zwei schnellen Wechseln nicht zweimal „anlegen“ wird. */
  private queue: Promise<unknown> = Promise.resolve();
  private started = false;

  /** Gespeicherter Stand; `null`, solange es weder lokal noch auf dem Server Einstellungen gibt. */
  readonly stored = this.store.live(
    async (db) =>
      ((await db.records(SETTINGS_ENTITY).toCollection().first()) as Partial<UserSettings>) ?? null,
    null as Partial<UserSettings> | null,
  );

  readonly aiEnabled = computed(() => this.stored()?.aiEnabled ?? SETTINGS_DEFAULTS.aiEnabled);
  readonly logEffort = computed(() => this.stored()?.logEffort ?? SETTINGS_DEFAULTS.logEffort);
  readonly logNote = computed(() => this.stored()?.logNote ?? SETTINGS_DEFAULTS.logNote);
  readonly undoSeconds = computed(
    () => this.stored()?.undoSeconds ?? SETTINGS_DEFAULTS.undoSeconds,
  );

  readonly reminderEnabled = computed(
    () => this.stored()?.reminderEnabled ?? SETTINGS_DEFAULTS.reminderEnabled,
  );
  readonly reminderTime = computed(
    () => this.stored()?.reminderTime ?? SETTINGS_DEFAULTS.reminderTime,
  );
  readonly reminderDays = computed(
    () => this.stored()?.reminderDays ?? SETTINGS_DEFAULTS.reminderDays,
  );
  readonly notifyPlanProposal = computed(
    () => this.stored()?.notifyPlanProposal ?? SETTINGS_DEFAULTS.notify,
  );
  readonly notifyProposalExpiring = computed(
    () => this.stored()?.notifyProposalExpiring ?? SETTINGS_DEFAULTS.notify,
  );
  readonly notifyCoachAnswer = computed(
    () => this.stored()?.notifyCoachAnswer ?? SETTINGS_DEFAULTS.notify,
  );

  readonly singleKeyShortcuts = computed(
    () => this.stored()?.singleKeyShortcuts ?? SETTINGS_DEFAULTS.singleKeyShortcuts,
  );

  /** Überträgt jeden neuen Stand (auch von anderen Geräten) auf die Darstellung. */
  start(): void {
    if (this.started) return;
    this.started = true;
    effect(
      () => {
        const settings = this.stored();
        if (settings) untracked(() => this.preferences.applySynced(settings));
      },
      { injector: this.injector },
    );
    // Einzeltasten-Kürzel (#127) gelten über den Dienst der Kürzel, nicht über die Darstellung. Erst mit
    // gelesenem Stand, sonst überschriebe der Standard kurz den gemerkten Wert dieses Geräts.
    effect(
      () => {
        if (this.stored()) this.shortcuts.singleKeys.set(this.singleKeyShortcuts());
      },
      { injector: this.injector },
    );
  }

  /**
   * Ändert Einstellungen: wirkt sofort auf diesem Gerät, wird lokal gespeichert und geht über die
   * Warteschlange an den Server, auch offline.
   */
  update(patch: Partial<UserSettings>): Promise<void> {
    this.preferences.applySynced(patch);
    if (typeof patch.singleKeyShortcuts === 'boolean') {
      this.shortcuts.singleKeys.set(patch.singleKeyShortcuts);
    }
    const work = this.queue.then(() => this.write(patch));
    this.queue = work.catch(() => undefined);
    return work;
  }

  private async write(patch: Partial<UserSettings>): Promise<void> {
    const db = await this.store.database();
    // Offline gestartet fehlt das Konto; die lokale Datenbank kennt die Profil-ID trotzdem.
    const id = this.account.account()?.id ?? (await this.store.profileId());
    if (!id) return;
    const existing = await db.records(SETTINGS_ENTITY).get(id);
    // Ohne lokalen Stand anlegen; gibt es ihn auf dem Server schon, gilt es dort als Änderung.
    const change = { entity: SETTINGS_ENTITY, id, patch };
    try {
      await this.store.write({ ...change, op: existing ? 'UPDATE' : 'CREATE' });
    } catch (error) {
      // Der Abgleich (oder ein anderer Tab) hat den Stand zwischen Lesen und Schreiben angelegt.
      if (!(error instanceof LocalChangeError) || error.reason !== 'exists') throw error;
      await this.store.write({ ...change, op: 'UPDATE' });
    }
  }
}
