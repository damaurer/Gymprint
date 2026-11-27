import { InjectionToken } from '@angular/core';

import { gymChangeCommunityRule } from '../gyms/gym-change-conflict';
import { gymCommunityRule } from '../gyms/gym-community';
import { gymMirrorFollowUp } from '../gyms/gym-mirror';
import type { LocalDb } from './local-db';

/**
 * Regel für Gemeinschaftsoperationen einer Entität (`op: COMMUNITY`, #82): was „trotzdem“ beim erneuten Senden
 * mitgibt und wie lokale Verweise auf ein Objekt umziehen, das es auf dem Server schon gibt.
 */
export interface CommunityRule {
  readonly entity: string;
  /** Felder, mit denen „eigene Fassung behalten“ die Operation erneut sendet (Gyms: `createDespiteDuplicates`). */
  readonly insist: Readonly<Record<string, unknown>>;
  /** Tabellen, die `adopt` anfasst; sie gehören zur Transaktion der Klärung. */
  readonly tables: readonly string[];
  /**
   * Hängt lokale Verweise und noch nicht gesendete Operationen von `localId` auf `serverId` um; `null` entfernt sie
   * (Anlegen abgelehnt). Läuft in der Transaktion der Klärung.
   */
  adopt(db: LocalDb, localId: string, serverId: string | null): Promise<void>;
}

export const COMMUNITY_RULES = new InjectionToken<readonly CommunityRule[]>('COMMUNITY_RULES', {
  factory: () => [gymCommunityRule, gymChangeCommunityRule],
});

/**
 * Arbeit nach jedem erfolgreichen Abgleich (#82), z. B. den Stand gemeinsamer Daten nachladen, wenn sich der
 * Spiegelungsumfang geändert hat. Fehler hier lassen den Abgleich scheitern und kommen mit dem nächsten Versuch erneut;
 * still bleibende Fehler fängt die Folgearbeit selbst.
 */
export interface SyncFollowUp {
  afterSync(db: LocalDb): Promise<void>;
}

export const SYNC_FOLLOW_UPS = new InjectionToken<readonly SyncFollowUp[]>('SYNC_FOLLOW_UPS', {
  factory: () => [gymMirrorFollowUp()],
});
