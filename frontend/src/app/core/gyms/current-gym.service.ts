import { HttpClient } from '@angular/common/http';
import {
  DOCUMENT,
  DestroyRef,
  Injectable,
  InjectionToken,
  Injector,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  type CurrentGym,
  DETECTION_TIMEOUT_MS,
  type Detection,
  type GymDistance,
  type GymSource,
  RETURN_AFTER_MS,
  type StoredGym,
  currentGym,
  decide,
  distances,
  readStoredGym,
} from './current-gym';
import { GYM_ENTITY, GYM_PREFERENCE_ENTITY, type Gym, type GymPreference } from './gym';
import { GymStore } from './gym.service';
import { CURRENT_LOCATION, LocationError, type OneTimeLocation } from './location';

/** Schlüssel in `meta` (Datenbank je Person, nie synchronisiert). */
export const CURRENT_GYM_KEY = 'currentGym';
export const GYM_DETECTION_KEY = 'gymDetection';

/** Wartezeit auf den Standort; in Tests kürzer. */
export const GYM_DETECTION_TIMEOUT = new InjectionToken<number>('GYM_DETECTION_TIMEOUT', {
  factory: () => DETECTION_TIMEOUT_MS,
});

/** Ausgang für die anonymen Zähler (`GymDetectionMetrics` auf dem Server). */
type Outcome = 'known' | 'other' | 'choice' | 'none' | 'timeout' | 'denied' | 'unavailable';

/** Wahl in der Gym-Auswahl (`GymChoiceSheet`). */
export type GymChoice =
  | { readonly gymId: string; readonly gym: Gym }
  | { readonly none: true }
  | { readonly create: true };

export interface GymChoiceData {
  /** Gyms in der Nähe aus einer Bestimmung; sonst festes Gym, Anbieter-Standorte und Favoriten. */
  readonly nearby?: readonly GymDistance[];
  /** Ohne „Gym anlegen“ (im Training). */
  readonly withoutCreate?: boolean;
  /** Das gerade gesetzte Gym (markiert); `null` = ohne Gym. */
  readonly currentId?: string | null;
}

/** Standort für „Gym hier anlegen“: nur im Speicher, höchstens so lange. */
const HERE_VALID_MS = 10 * 60_000;

/**
 * Das aktuelle Gym (#86, docs/02 §3.7.13, ADR 0059): je Person und Gerät gespeichert (Tabelle `meta`), mit Art der
 * Bestimmung. Mit Zustimmung auf diesem Gerät (FA-GYM-21) fragt es beim Öffnen und nach mehr als 30 Minuten im
 * Hintergrund einmal den Standort ab (höchstens 5 Sekunden, kein `watchPosition`), gleicht zuerst lokal gegen die
 * gespiegelten Gyms ab und fragt nur ohne lokales Ergebnis den Server (E-22). Die Oberfläche wartet nie darauf.
 * Koordinaten bleiben nur im Speicher (FR-21); an den Server gehen nur anonyme Zähler zum Ausgang.
 */
@Injectable({ providedIn: 'root' })
export class CurrentGymService {
  private readonly store = inject(LocalStore);
  private readonly gyms = inject(GymStore);
  private readonly http = inject(HttpClient);
  private readonly connectivity = inject(ConnectivityService);
  private readonly locate = inject(CURRENT_LOCATION);
  private readonly timeout = inject(GYM_DETECTION_TIMEOUT);
  private readonly now = inject(LOCAL_NOW);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly injector = inject(Injector);
  private readonly document = inject(DOCUMENT);

  private readonly storedEntry = this.store.live(
    async (db) => ({
      db: db.name as string | null,
      value: readStoredGym((await db.meta.get(CURRENT_GYM_KEY))?.value),
    }),
    { db: null as string | null, value: null as StoredGym | null },
  );
  /**
   * Zuletzt hier gespeicherte Wahl: gilt sofort, denn die Abfrage der Datenbank zieht erst etwas später nach (der
   * Gymwechsel im Training liest das aktuelle Gym direkt nach der Wahl). Nur für die Datenbank, in die sie ging.
   */
  private readonly written = signal<{ db: string; value: StoredGym } | null>(null);
  private readonly stored = computed<StoredGym | null>(() => {
    const entry = this.storedEntry();
    const written = this.written();
    if (written && written.db === entry.db && (!entry.value || written.value.at >= entry.value.at))
      return written.value;
    return entry.value;
  });

  /** Zustimmung zur automatischen Erkennung auf diesem Gerät (`undefined`, solange nicht gelesen). */
  private readonly consentEntry = this.store.live<boolean | undefined>(
    async (db) => (await db.meta.get(GYM_DETECTION_KEY))?.value === true,
    undefined,
  );
  readonly consent = computed(() => this.consentEntry() === true);

  /** Läuft gerade eine Bestimmung (Gym-Chip zeigt einen dezenten Ladezustand). */
  readonly detecting = signal(false);
  /** Die Browserfreigabe ist abgelehnt (Hinweis in den Einstellungen). */
  readonly blocked = signal(false);
  /** Takt für den Ablauf einer Wahl; steigt beim Zurückkehren in die App. */
  private readonly tick = signal(0);

  /** Das aktuelle Gym mit Art der Bestimmung. */
  readonly current = computed<CurrentGym>(() => {
    this.tick();
    return currentGym(this.stored(), this.gyms.preference(), this.now().getTime());
  });

  /** Das aktuelle Gym als Datensatz (gespiegelt oder zuletzt gesehen); `null` ohne Gym. */
  readonly gym = computed<Gym | null>(() => {
    const id = this.current().gymId;
    if (!id) return null;
    return this.gyms.mirrored(id) ?? this.seen().get(id) ?? null;
  });

  /** Name des aktuellen Gyms, auch wenn es nicht gespiegelt ist. */
  readonly name = computed<string | null>(() => {
    const gym = this.gym();
    if (gym) return gym.name;
    const stored = this.stored();
    return stored && stored.gymId === this.current().gymId ? stored.name : null;
  });

  /** Gyms aus Serverantworten dieser Sitzung (Bestimmung, Auswahl), damit Name und Koordinaten bekannt sind. */
  private readonly seen = signal(new Map<string, Gym>());
  private started = false;
  private running: Promise<void> | null = null;
  /** Ob in dieser Sitzung schon eine Bestimmung lief (Zustimmung vor dem Start der Hintergrundarbeit). */
  private detectedOnce = false;
  /** Ob der Hinweis „Kein bekanntes Gym in der Nähe“ in dieser Sitzung schon kam. */
  private nothingShown = false;
  private hiddenAt: number | null = null;
  private here: { location: OneTimeLocation; at: number } | null = null;

  /**
   * Startet die Bestimmung beim Öffnen und meldet sich für das Zurückkehren an; mehrfacher Aufruf schadet nicht. Die
   * Bestimmung läuft im Hintergrund.
   */
  start(): void {
    if (this.started) return;
    this.started = true;
    const onVisibility = () => {
      if (this.document.visibilityState === 'hidden') {
        this.hiddenAt = this.now().getTime();
        return;
      }
      const away = this.hiddenAt === null ? 0 : this.now().getTime() - this.hiddenAt;
      this.hiddenAt = null;
      this.tick.update((value) => value + 1);
      if (away > RETURN_AFTER_MS) void this.detectIfAllowed();
    };
    this.document.addEventListener('visibilitychange', onVisibility);
    this.injector
      .get(DestroyRef)
      .onDestroy(() => this.document.removeEventListener('visibilitychange', onVisibility));
    // Die Hintergrundarbeit startet erst nach der ersten Seite (ADR 0114); hat die Zustimmung in den Einstellungen bis
    // dahin schon eine Bestimmung ausgelöst, genügt diese (sonst fragte das Gerät zweimal nach dem Standort, #297)
    if (!this.detectedOnce) void this.detectIfAllowed();
  }

  /** Wahl der Person (Gym-Auswahl, Training): gilt auf diesem Gerät, bis sie abläuft oder neu bestimmt wird. */
  async choose(
    gym: Gym | Pick<Gym, 'id' | 'name'> | null,
    source: GymSource = 'chosen',
  ): Promise<void> {
    if (gym && 'providerId' in gym) this.remember([gym]);
    const value: StoredGym = {
      gymId: gym?.id ?? null,
      source: gym ? source : 'none',
      name: gym?.name ?? null,
      at: this.now().toISOString(),
    };
    const db = await this.store.database();
    await db.meta.put({ key: CURRENT_GYM_KEY, value });
    this.written.set({ db: db.name, value });
  }

  /**
   * Zustimmung an oder aus (FA-GYM-21, NFA-12). An: sofort eine Bestimmung (die Browserfrage folgt dabei). Aus: keine
   * Abfrage mehr; ein erkanntes Gym bleibt bis zum Ablauf stehen.
   */
  async setConsent(on: boolean): Promise<void> {
    await (await this.store.database()).meta.put({ key: GYM_DETECTION_KEY, value: on });
    if (on) {
      await this.detect();
      return;
    }
    this.blocked.set(false);
    // Widerruf: auch der Standort für „Gym hier anlegen“ ist sofort vergessen (FR-21)
    this.here = null;
  }

  /** Eine Bestimmung, wenn zugestimmt ist; sonst nichts. */
  async detectIfAllowed(): Promise<void> {
    const db = await this.store.database();
    if ((await db.meta.get(GYM_DETECTION_KEY))?.value !== true) return;
    await this.detect();
  }

  /**
   * Standort für „Gym hier anlegen“ (FA-GYM-25), einmal abholbar und nur kurz gültig; danach ist er vergessen.
   */
  takeHere(): OneTimeLocation | null {
    const here = this.here;
    this.here = null;
    return here && this.now().getTime() - here.at < HERE_VALID_MS ? here.location : null;
  }

  /** Eine Bestimmung jetzt; läuft schon eine, wartet der Aufruf auf diese. */
  detect(): Promise<void> {
    this.running ??= this.run().finally(() => (this.running = null));
    return this.running;
  }

  private async run(): Promise<void> {
    this.detectedOnce = true;
    this.detecting.set(true);
    try {
      let location: OneTimeLocation;
      try {
        location = await this.position();
        this.blocked.set(false);
      } catch (error) {
        const reason = error instanceof LocationError ? error.reason : 'unavailable';
        if (reason === 'denied') this.blocked.set(true);
        this.report(
          reason === 'denied' ? 'denied' : error === TIMEOUT ? 'timeout' : 'unavailable',
          'none',
        );
        return;
      }
      // Zuerst lokal: festes Gym, Anbieter-Standorte, Favoriten und zuletzt genutzte aus dem Spiegel (E-22)
      // Direkt aus der Datenbank: Beim Öffnen sind die Signals des Spiegels vielleicht noch nicht gelesen
      const db = await this.store.database();
      const mirrored = (await db.records(GYM_ENTITY).toArray()) as unknown as Gym[];
      const preference = ((await db.records(GYM_PREFERENCE_ENTITY).toCollection().first()) ??
        null) as unknown as GymPreference | null;
      let via: 'local' | 'server' = 'local';
      // Eine frühere Wahl unter mehreren Gyms am Standort gilt weiter (keine Auswahl bei jedem Öffnen)
      const currentId = this.current().gymId;
      let detection = decide(
        distances(mirrored, location),
        location.accuracy,
        preference,
        currentId,
      );
      if (detection.kind === 'none' && this.connectivity.online()) {
        // Höchstens 10 s (eine hängende Verbindung hält den Ladezustand des Chips nicht fest)
        const result = await within(this.gyms.nearby(location), SERVER_TIMEOUT_MS).catch(
          () => null,
        );
        if (result && !result.offline) {
          via = 'server';
          const hits = result.hits.filter((hit): hit is GymDistance => hit.distanceMeters !== null);
          this.remember(hits.map((hit) => hit.gym));
          detection = decide(hits, location.accuracy, preference, currentId);
        }
      }
      this.report(detection.kind, via);
      await this.apply(detection, location, preference);
    } finally {
      this.detecting.set(false);
    }
  }

  private async apply(
    detection: Detection,
    location: OneTimeLocation,
    preference: GymPreference | null,
  ): Promise<void> {
    switch (detection.kind) {
      case 'known':
        await this.choose(detection.gym, 'location');
        return;
      case 'other': {
        const before = this.current().gymId;
        await this.choose(detection.gym, 'location');
        // Einmal je Wechsel: „Erkannt: Studio Mitte · Ändern“
        if (before !== detection.gym.id)
          this.toasts.show(this.text('gym.detect.recognized', { name: detection.gym.name }), {
            actionLabel: this.text('gym.detect.change'),
            action: () => void this.openChoice(),
          });
        return;
      }
      case 'choice':
        // Im Training nicht ungefragt ein Sheet öffnen: dort wechselt man über den Gym-Chip
        if (this.router.url.startsWith('/workout'))
          this.toasts.show(this.text('gym.detect.several'), {
            actionLabel: this.text('gym.detect.choose'),
            action: () => void this.openChoice(detection.hits),
          });
        else await this.openChoice(detection.hits);
        return;
      case 'none':
        // Festes Gym bleibt; Angebot „Gym hier anlegen“ mit dem Standort als Koordinaten (FA-GYM-23, FA-GYM-25)
        this.here = { location, at: this.now().getTime() };
        // Der Hinweis nur ohne festes Gym und höchstens einmal je App-Start (Maurer, 11.12.2026)
        if (preference?.homeGymId || this.nothingShown) return;
        this.nothingShown = true;
        this.toasts.show(this.text('gym.detect.nothing'), {
          actionLabel: this.text('gym.detect.createHere'),
          action: () => void this.router.navigate(['/gyms/new'], { queryParams: { here: 1 } }),
        });
        return;
    }
  }

  /**
   * Öffnet die Gym-Auswahl (`GymAuswahl`) und übernimmt die Wahl; liefert sie (oder `undefined` bei Abbruch). „Gym
   * anlegen“ führt zum Anlegen.
   */
  async openChoice(
    nearby?: readonly GymDistance[],
    options: { readonly withoutCreate?: boolean } = {},
  ): Promise<GymChoice | undefined> {
    const [{ SheetService }, { GymChoiceSheet }] = await Promise.all([
      import('../../shared/ui/sheet/sheet.service'),
      import('../../features/gym-choice/gym-choice-sheet'),
    ]);
    const choice = await this.injector
      .get(SheetService)
      .open<GymChoice, GymChoiceData>(GymChoiceSheet, {
        label: this.text('gym.choice.title'),
        data: { nearby, withoutCreate: options.withoutCreate, currentId: this.current().gymId },
      }).result;
    if (!choice) return undefined;
    if ('create' in choice) {
      await this.router.navigate(['/gyms/new']);
      return choice;
    }
    const fromLocation =
      'gym' in choice && nearby?.some((hit) => hit.gym.id === choice.gymId) === true;
    await this.choose('gym' in choice ? choice.gym : null, fromLocation ? 'location' : 'chosen');
    return choice;
  }

  /** Gym nach ID aus Spiegel oder dieser Sitzung. */
  known(id: string): Gym | null {
    return this.gyms.mirrored(id) ?? this.seen().get(id) ?? null;
  }

  private remember(gyms: readonly Gym[]): void {
    if (gyms.length === 0) return;
    const next = new Map(this.seen());
    for (const gym of gyms) next.set(gym.id, gym);
    this.seen.set(next);
  }

  /** Standort einmal, höchstens `timeout` Millisekunden. */
  private position(): Promise<OneTimeLocation> {
    return new Promise<OneTimeLocation>((resolve, reject) => {
      const timer = setTimeout(() => reject(TIMEOUT), this.timeout);
      this.locate().then(
        (location) => {
          clearTimeout(timer);
          resolve(location);
        },
        (error: unknown) => {
          clearTimeout(timer);
          reject(error);
        },
      );
    });
  }

  /** Anonymer Zähler (FR-21): nur der Ausgang, nie Standort oder Gym; Fehler zählen nicht. */
  private report(outcome: Outcome, via: 'local' | 'server' | 'none'): void {
    if (this.connectivity.offline()) return;
    void firstValueFrom(this.http.post('/api/gyms/detections', { outcome, via })).catch(
      () => undefined,
    );
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

const TIMEOUT = new Error('timeout');

/** Wartezeit auf die Umkreisabfrage beim Server. */
const SERVER_TIMEOUT_MS = 10_000;

function within<T>(promise: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(() => reject(TIMEOUT), ms);
    promise.then(
      (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      (error: unknown) => {
        clearTimeout(timer);
        reject(error);
      },
    );
  });
}
