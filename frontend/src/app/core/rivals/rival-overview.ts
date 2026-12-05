/**
 * Übersicht des Kontrahenten-Modus im Client (#120, FA-RIVAL-16 bis -18, -25, ADR 0093): Antworten des Servers und
 * die Regeln, die der Client allein aus ihnen ableitet (Zustand eines Kontrahenten, Gruppen nach Tagen, ungelesen).
 */
import { RECENTLY_STARTED_MINUTES } from './rival-events';
import type { RivalReactionOption } from './rival-reactions';

/** Name wie `RivalContactService.MUTE_ENTITY` und Tabelle in `local-schema.ts`; ID ist die andere Person. */
export const RIVAL_MUTE_ENTITY = 'rival-mute';

/** Ab so vielen Kontrahenten steht am Ende der Reihe „Alle“ (docs/04 §5.21). */
export const ALL_RIVALS_FROM = 10;

/** Höchstens so viele Kreise zeigt die Dashboard-Karte, dann „+n“ (docs/04 §5.3). */
export const CARD_AVATARS = 5;

/** Ohne Mitteilung in so vielen Tagen tritt die Dashboard-Karte zurück (docs/04 §5.3). */
export const CARD_QUIET_DAYS = 7;

/** Ein Kontrahent (`RivalContactService.ContactDto`). */
export interface RivalContact {
  readonly id: string;
  readonly name: string | null;
  readonly firstName: string | null;
  readonly connectedAt: string;
  readonly lastActivityAt: string;
  readonly lastStartedAt: string | null;
  readonly lastStartedPlan: string | null;
  readonly paused: boolean;
  readonly muted: boolean;
}

/** Antwort von `GET /api/rivals/contacts`. */
export interface RivalContacts {
  readonly status: string;
  readonly max: number;
  readonly rivals: readonly RivalContact[];
  /** Zeitpunkte der jüngsten eingegangenen Mitteilungen und Reaktionen, neueste zuerst. */
  readonly incoming: readonly string[];
}

/** Eine Reaktion unter einer Mitteilung. */
export interface RivalReactionLine {
  readonly id: string;
  readonly personId: string;
  /** Name der reagierenden Person; bei der eigenen leer. */
  readonly name: string | null;
  readonly emoji: string | null;
  readonly text: string;
  readonly own: boolean;
}

/** Ein Eintrag des Verlaufs (`RivalContactService.HistoryEntryDto`). */
export interface RivalHistoryEntry {
  readonly id: string;
  readonly kind: 'started' | 'record';
  readonly own: boolean;
  readonly senderId: string;
  /** Name des Absenders; bei eigenen Mitteilungen leer (der Text ist ein ganzer Satz mit „Du“). */
  readonly sender: string | null;
  readonly text: string;
  readonly occurredAt: string;
  readonly late: boolean;
  readonly reactions: readonly RivalReactionLine[];
  readonly options: readonly RivalReactionOption[];
  readonly chosen: string | null;
}

/** Eine Seite des Verlaufs. */
export interface RivalHistoryPage {
  readonly entries: readonly RivalHistoryEntry[];
  readonly next: string | null;
}

/** Wochenvergleich (FA-RIVAL-25). */
export interface RivalWeek {
  readonly mineWorkouts: number;
  readonly mineRecords: number;
  readonly theirWorkouts: number;
  readonly theirRecords: number;
}

/** Antwort von `GET /api/rivals/contacts/{id}`. */
export interface RivalDetail {
  readonly rival: RivalContact;
  readonly week: RivalWeek;
}

/** Eine blockierte Person. */
export interface RivalBlocked {
  readonly id: string;
  readonly name: string;
  readonly blockedAt: string;
}

/** Anlässe einer Meldung (Artboard `KontrahentMelden`, `RivalReportStore.REASONS`). */
export const REPORT_REASONS = ['unwanted', 'reactions', 'name', 'other'] as const;
export type RivalReportReason = (typeof REPORT_REASONS)[number];

/** Eigene Stummschaltung im Spiegel. */
export interface RivalMuteRecord {
  readonly id: string;
  readonly muted: boolean;
}

/** Zustand eines Kontrahenten in der Reihe; Reihenfolge der Wichtigkeit für den Text darunter. */
export type RivalState = 'started' | 'today' | 'paused' | 'idle';

/** In der letzten Stunde gestartet (Ring; kein „trainiert gerade“, docs/02 §3.8a). */
export function recentlyStarted(contact: Pick<RivalContact, 'lastStartedAt'>, now: Date): boolean {
  if (!contact.lastStartedAt) return false;
  const diff = now.getTime() - new Date(contact.lastStartedAt).getTime();
  return diff >= 0 && diff < RECENTLY_STARTED_MINUTES * 60_000;
}

/** Heute (Ortszeit des Geräts) ein Training gestartet (Punkt). */
export function trainedToday(contact: Pick<RivalContact, 'lastStartedAt'>, now: Date): boolean {
  return !!contact.lastStartedAt && sameDay(new Date(contact.lastStartedAt), now);
}

export function rivalState(
  contact: Pick<RivalContact, 'lastStartedAt' | 'paused'>,
  now: Date,
): RivalState {
  if (contact.paused) return 'paused';
  if (recentlyStarted(contact, now)) return 'started';
  if (trainedToday(contact, now)) return 'today';
  return 'idle';
}

/** Ungelesene Mitteilungen und Reaktionen nach dem Lesestand; ohne Lesestand alle. */
export function unreadCount(
  incoming: readonly string[],
  readAt: string | null | undefined,
): number {
  if (!readAt) return incoming.length;
  const read = new Date(readAt).getTime();
  return incoming.filter((at) => new Date(at).getTime() > read).length;
}

/** Ein Tag des Verlaufs: `today`, `yesterday` oder das Datum (Mitternacht Ortszeit). */
export interface RivalHistoryDay {
  readonly key: string;
  readonly label: 'today' | 'yesterday' | 'date';
  readonly date: Date;
  readonly entries: readonly RivalHistoryEntry[];
}

/** Gruppiert den Verlauf nach Tagen (Ortszeit), neueste zuerst wie geliefert. */
export function groupByDay(entries: readonly RivalHistoryEntry[], now: Date): RivalHistoryDay[] {
  const days: { key: string; date: Date; entries: RivalHistoryEntry[] }[] = [];
  for (const entry of entries) {
    const at = new Date(entry.occurredAt);
    const date = new Date(at.getFullYear(), at.getMonth(), at.getDate());
    const key = date.toISOString();
    const last = days.at(-1);
    if (last?.key === key) last.entries.push(entry);
    else days.push({ key, date, entries: [entry] });
  }
  const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1);
  return days.map((day) => ({
    ...day,
    label: sameDay(day.date, now) ? 'today' : sameDay(day.date, yesterday) ? 'yesterday' : 'date',
  }));
}

/** Kontrahenten mit dem lokalen Stand der Stummschaltung (offline umgeschaltet, noch nicht neu geladen). */
export function withLocalMutes(
  contacts: readonly RivalContact[],
  mutes: ReadonlyMap<string, boolean>,
): RivalContact[] {
  return contacts.map((contact) =>
    mutes.has(contact.id) && mutes.get(contact.id) !== contact.muted
      ? { ...contact, muted: mutes.get(contact.id)! }
      : contact,
  );
}

/**
 * Verlauf ohne eine Person (nach Beenden oder Blockieren, FA-RIVAL-18): ihre Mitteilungen und ihre Reaktionen auf eigene
 * Mitteilungen fallen weg.
 */
export function withoutRival(page: RivalHistoryPage, rival: string): RivalHistoryPage {
  return {
    ...page,
    entries: page.entries
      .filter((entry) => entry.own || entry.senderId !== rival)
      .map((entry) =>
        entry.own && entry.reactions.some((line) => line.personId === rival)
          ? { ...entry, reactions: entry.reactions.filter((line) => line.personId !== rival) }
          : entry,
      ),
  };
}

/** Suche in „Alle“: Name enthält den Suchtext, ohne Groß- und Kleinschreibung. */
export function matchesSearch(contact: Pick<RivalContact, 'name'>, query: string): boolean {
  const needle = query.trim().toLocaleLowerCase();
  return !needle || (contact.name ?? '').toLocaleLowerCase().includes(needle);
}

function sameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}
