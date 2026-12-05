import { HttpClient, HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import {
  Injectable,
  Injector,
  Signal,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { FirstRenderService } from '../performance/first-render.service';
import type { LocalDb } from '../offline/local-db';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import {
  EXERCISE_LIBRARY_META,
  EXERCISE_LIBRARY_TABLE,
  type LibraryExercise,
  type LibraryMirrorState,
  type LibrarySnapshot,
  type LibraryVersion,
} from './exercise-library';
import { OWN_EXERCISE_ENTITY, toLibraryExercise } from './own-exercise';

/** Höchstens so oft fragt die App die Version ab (Start, Wiederverbindung, Aufruf der Bibliothek). */
export const LIBRARY_CHECK_INTERVAL_MS = 5 * 60_000;

/** Ergebnis einer Prüfung der Spiegelung. */
export type LibraryRefresh = 'unchanged' | 'updated' | 'skipped' | 'failed';

/**
 * Spiegelung der gemeinsamen Übungsbibliothek im Gerät (#55, docs/02 §3.6, ADR 0030). Beim Start, nach
 * Wiederverbindung und beim Aufruf der Bibliothek fragt sie die Version ab; nur wenn sie sich geändert hat, lädt sie
 * den Gesamtabzug (gzip, `If-None-Match` mit der gespiegelten Version) und ersetzt die lokale Tabelle in einer
 * Transaktion. Die Tabelle ist ein Lesespiegel des Servers: Sie läuft nicht über die Warteschlange.
 */
/** Übungen je Schreibvorgang beim Spiegeln; kleiner als ein langer Task (50 ms) bei gedrosselter CPU. */
const LIBRARY_WRITE_BATCH = 200;

@Injectable({ providedIn: 'root' })
export class ExerciseLibraryService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly account = inject(AccountService);
  private readonly now = inject(LOCAL_NOW);
  private readonly injector = inject(Injector);
  private readonly firstRender = inject(FirstRenderService);

  private readonly loadingState = signal(false);
  private readonly failedState = signal(false);
  private running: Promise<LibraryRefresh> | null = null;
  private lastCheck = 0;
  private started = false;
  private exercisesSignal?: Signal<LibraryExercise[] | null>;
  private mirroredSignal?: Signal<LibraryExercise[] | null>;
  private ownSignal?: Signal<LibraryExercise[] | null>;

  /**
   * Der Gesamtabzug wird gerade geladen; bei leerem Spiegel schon während der Versionsabfrage, damit die Bibliothek
   * beim ersten Start nicht kurz „nicht geladen“ zeigt.
   */
  readonly loading = this.loadingState.asReadonly();
  /** Die letzte Prüfung ist gescheitert; die gespiegelte Fassung bleibt nutzbar. */
  readonly failed = this.failedState.asReadonly();
  /** Stand der Spiegelung; `null`, solange nichts gespiegelt ist oder keine Datenbank offen ist. */
  readonly mirror = this.store.live(
    async (db) =>
      ((await db.meta.get(EXERCISE_LIBRARY_META))?.value as LibraryMirrorState | undefined) ?? null,
    null,
    this.injector,
  );

  /**
   * Alle Übungen: der Spiegel (auch deaktivierte und zusammengeführte, auf die Pläne zeigen) und die eigenen Übungen
   * der Person (#56), die bei gleicher ID den Spiegel ersetzen (lokale Änderungen sind neuer). `null`, bis die
   * Datenbank gelesen ist. Erst beim ersten Zugriff abonniert, damit Bereiche ohne Bibliothek nichts laden.
   */
  exercises(): LibraryExercise[] | null {
    // Außerhalb des reaktiven Kontexts anlegen: Aufrufer lesen das Signal oft aus einem computed
    this.exercisesSignal ??= untracked(() => {
      this.mirroredSignal = this.store.live(
        (db) => db.table<LibraryExercise, string>(EXERCISE_LIBRARY_TABLE).toArray(),
        null,
        this.injector,
      );
      this.ownSignal = this.store.live(
        async (db) => (await db.records(OWN_EXERCISE_ENTITY).toArray()).map(toLibraryExercise),
        null,
        this.injector,
      );
      return computed(() => merge(this.mirroredSignal!(), this.ownSignal!()));
    });
    return this.exercisesSignal();
  }

  /** IDs der eigenen Übungen der Person, auch vorgeschlagener (sie stehen in ihrer Tabelle `exercise`). */
  ownIds(): ReadonlySet<string> {
    this.exercises();
    return new Set((this.ownSignal!() ?? []).map((exercise) => exercise.id));
  }

  /**
   * Prüft beim Öffnen der Datenbank und nach jeder Wiederverbindung; beim Start erst nach der ersten Seite, damit der
   * Gesamtabzug beim ersten Besuch nicht mit deren Bausteinen um die Leitung konkurriert (#258).
   */
  start(): void {
    if (this.started) return;
    this.started = true;
    effect(
      () => {
        if (
          this.firstRender.done() &&
          this.store.ready() &&
          this.connectivity.online() &&
          !this.account.sessionExpired()
        )
          untracked(() => void this.refresh({ force: true }));
      },
      { injector: this.injector },
    );
  }

  /** Eine eigene Übung oder eine aus dem Spiegel; `undefined`, wenn sie in beiden fehlt. */
  async find(id: string): Promise<LibraryExercise | undefined> {
    const db = await this.store.database();
    const own = await db.records(OWN_EXERCISE_ENTITY).get(id);
    if (own) return toLibraryExercise(own);
    return db.table<LibraryExercise, string>(EXERCISE_LIBRARY_TABLE).get(id);
  }

  /** Eine Übung vom Server, wenn sie (noch) nicht gespiegelt ist. */
  fetch(id: string): Promise<LibraryExercise> {
    return firstValueFrom(
      this.http.get<LibraryExercise>(`/api/exercises/${encodeURIComponent(id)}`),
    );
  }

  /**
   * Gleicht die Spiegelung mit dem Server ab. Ohne `force` höchstens alle fünf Minuten; eine laufende Prüfung wird
   * geteilt. Fehler landen nicht beim Aufrufer, sondern in `failed`.
   */
  refresh({ force = false }: { force?: boolean } = {}): Promise<LibraryRefresh> {
    if (this.running) return this.running;
    if (this.connectivity.offline() || this.account.sessionExpired() || !this.store.ready())
      return Promise.resolve('skipped');
    if (!force && this.now().getTime() - this.lastCheck < LIBRARY_CHECK_INTERVAL_MS)
      return Promise.resolve('skipped');
    this.running = this.run().finally(() => (this.running = null));
    return this.running;
  }

  private async run(): Promise<LibraryRefresh> {
    this.lastCheck = this.now().getTime();
    try {
      const db = await this.store.database();
      const mirrored = (await db.meta.get(EXERCISE_LIBRARY_META))?.value as
        LibraryMirrorState | undefined;
      if (!mirrored || mirrored.count === 0) this.loadingState.set(true);
      const current = await firstValueFrom(
        this.http.get<LibraryVersion>('/api/exercises/library-version'),
      );
      this.connectivity.markReachable();
      const checkedAt = this.now().toISOString();
      if (mirrored?.version === current.version && mirrored.count > 0) {
        await db.meta.put({ key: EXERCISE_LIBRARY_META, value: { ...mirrored, checkedAt } });
        this.failedState.set(false);
        return 'unchanged';
      }
      const result = await this.download(db, mirrored, checkedAt);
      this.failedState.set(false);
      return result;
    } catch (error) {
      if (error instanceof HttpErrorResponse && error.status === 0)
        this.connectivity.markUnreachable();
      this.failedState.set(true);
      return 'failed';
    } finally {
      this.loadingState.set(false);
    }
  }

  private async download(
    db: LocalDb,
    mirrored: LibraryMirrorState | undefined,
    checkedAt: string,
  ): Promise<LibraryRefresh> {
    this.loadingState.set(true);
    try {
      // Den Abzug komprimiert der Browser selbst aus (Accept-Encoding setzt er, nicht die App).
      const headers =
        mirrored && mirrored.count > 0
          ? new HttpHeaders({ 'If-None-Match': `"${mirrored.version}"` })
          : undefined;
      let snapshot: LibrarySnapshot;
      try {
        snapshot = await firstValueFrom(
          this.http.get<LibrarySnapshot>('/api/exercises/library', { headers }),
        );
      } catch (error) {
        // 304: Version wechselte zwischen beiden Abfragen zurück; die Spiegelung stimmt
        if (error instanceof HttpErrorResponse && error.status === 304 && mirrored) {
          await db.meta.put({ key: EXERCISE_LIBRARY_META, value: { ...mirrored, checkedAt } });
          return 'unchanged';
        }
        throw error;
      }
      const table = db.table<LibraryExercise, string>(EXERCISE_LIBRARY_TABLE);
      const state: LibraryMirrorState = {
        version: snapshot.version,
        dataVersion: snapshot.dataVersion,
        checkedAt,
        count: snapshot.exercises.length,
      };
      // Alles oder nichts: Suche und Pläne sehen nie eine halbe Bibliothek
      await db.transaction('rw', table, db.meta, async () => {
        await table.clear();
        // In Stapeln: Zwischen den Schreibvorgängen kommt der Browser zu Eingaben und Bildaufbau (#258)
        for (let start = 0; start < snapshot.exercises.length; start += LIBRARY_WRITE_BATCH)
          await table.bulkPut(snapshot.exercises.slice(start, start + LIBRARY_WRITE_BATCH));
        await db.meta.put({ key: EXERCISE_LIBRARY_META, value: state });
      });
      return 'updated';
    } finally {
      this.loadingState.set(false);
    }
  }
}

/** Spiegel und eigene Übungen zusammen; eigene ersetzen den Spiegel bei gleicher ID. */
function merge(
  mirrored: LibraryExercise[] | null,
  own: LibraryExercise[] | null,
): LibraryExercise[] | null {
  if (mirrored === null || own === null) return null;
  if (own.length === 0) return mirrored;
  const ids = new Set(own.map((exercise) => exercise.id));
  return [...mirrored.filter((exercise) => !ids.has(exercise.id)), ...own];
}
