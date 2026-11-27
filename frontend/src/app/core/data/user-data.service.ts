import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DOCUMENT, Injectable, InjectionToken, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { clearSessionStore } from '../auth/csrf-store';
import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  EXPORT_MIRROR_KEY,
  type ExportMirror,
  type ExportSections,
  LOCAL_EXPORT_SECTIONS,
  type UserDataExport,
  buildLocalExport,
  exportFileName,
} from './user-data-export';

export const EXPORT_URL = '/api/account/export';
export const ACCOUNT_URL = '/api/account';

/** Gespiegelte Abschnitte gelten so lange als frisch; danach holt die Einstellungsseite sie neu. */
export const EXPORT_MIRROR_MAX_AGE_MS = 60 * 60_000;

/** Speichert eine Datei beim Nutzer (Download); Tests ersetzen das. */
export const FILE_DOWNLOAD = new InjectionToken<(name: string, content: string) => void>(
  'FILE_DOWNLOAD',
  {
    factory: () => {
      const document = inject(DOCUMENT);
      return (name, content) => {
        const url = URL.createObjectURL(new Blob([content], { type: 'application/json' }));
        const link = document.createElement('a');
        link.href = url;
        link.download = name;
        document.body.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 0);
      };
    },
  },
);

/** Nach der Kontolöschung: neu laden auf der Willkommensseite (Sitzung und lokale Daten sind weg). */
export const LEAVE_APP = new InjectionToken<() => void>('LEAVE_APP', {
  factory: () => () => globalThis.location.assign('/welcome'),
});

/**
 * `server`: Datei vom Server · `device`: ohne Verbindung aus IndexedDB · `deviceWithoutMirror`: ohne Verbindung
 * und ohne gespiegelte Abschnitte (Profil, Einwilligungen); dann fehlen diese.
 */
export type ExportSource = 'server' | 'device' | 'deviceWithoutMirror';

/**
 * Datenauskunft und Kontolöschung im Client (#52, FA-SET-06, FA-AUTH-08). Der Export geht immer, ohne Verbindung
 * aus der lokalen Kopie im selben Format wie vom Server. Das Löschen geht nur online, verlangt eine doppelte
 * Bestätigung und räumt danach alles auf diesem Gerät ab.
 */
@Injectable({ providedIn: 'root' })
export class UserDataService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly confirmService = inject(ConfirmService);
  private readonly translate = inject(TranslateService);
  private readonly locals = inject(LOCAL_EXPORT_SECTIONS);
  private readonly now = inject(LOCAL_NOW);
  private readonly download = inject(FILE_DOWNLOAD);
  private readonly leave = inject(LEAVE_APP);

  /** Lädt alle eigenen Daten als Datei herunter; mit Verbindung erst nach dem Abgleich offener Änderungen. */
  async exportData(): Promise<ExportSource> {
    if (this.connectivity.online()) {
      try {
        await this.sync.sync();
        const text = await firstValueFrom(this.http.get(EXPORT_URL, { responseType: 'text' }));
        const exported = JSON.parse(text) as UserDataExport;
        await this.storeMirror(exported);
        this.download(exportFileName(exported.exportedAt), text);
        return 'server';
      } catch (error) {
        // Server nicht erreichbar (keine Antwort oder 5xx, z. B. 502 vom Proxy, wenn die App neu startet): wie
        // ohne Verbindung weiter; alles andere (z. B. 429, 401) meldet die Seite
        if (!(error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500)))
          throw error;
      }
    }
    return this.exportFromDevice();
  }

  /** Export ohne Server aus der lokalen Kopie. */
  async exportFromDevice(): Promise<ExportSource> {
    const db = await this.store.database();
    const mirror = await this.mirror();
    const exported = await buildLocalExport(db, this.locals, mirror, this.now());
    this.download(exportFileName(exported.exportedAt), JSON.stringify(exported));
    return mirror ? 'device' : 'deviceWithoutMirror';
  }

  /**
   * Spiegelt die Abschnitte, die der Client nicht selbst führt, für den Export ohne Verbindung. Ohne `force` nur,
   * wenn der Spiegel älter als eine Stunde ist. Fehler bleiben still; der nächste Aufruf versucht es erneut.
   */
  async refreshMirror({ force = false }: { force?: boolean } = {}): Promise<void> {
    if (this.connectivity.offline()) return;
    const mirror = await this.mirror();
    if (!force && mirror && this.now().getTime() - Date.parse(mirror.at) < EXPORT_MIRROR_MAX_AGE_MS)
      return;
    try {
      const exported = await firstValueFrom(
        this.http.get<UserDataExport>(EXPORT_URL, {
          params: { exclude: this.locals.map((local) => local.section) },
        }),
      );
      await this.storeMirror(exported, false);
    } catch {
      // Ohne Spiegel fehlen nur Profil und Einwilligungen im Export ohne Verbindung.
    }
  }

  /**
   * Konto samt aller Daten löschen (FA-AUTH-08): zwei Rückfragen, die zweite mit Bestätigungswort; nennt nicht
   * übertragene Änderungen. Nach Erfolg sind lokale Datenbank, Daten des Service Workers und Caches mit Bezug zur
   * Person gelöscht, die App startet auf der Willkommensseite. `false`, wenn die Person abbricht.
   */
  async deleteAccount(): Promise<boolean> {
    await this.store.settled();
    const pending = await this.store.pendingCount();
    const first = await this.confirmService.confirm({
      title: this.text('settings.danger.confirmTitle'),
      message: [
        this.text('settings.danger.consequences'),
        pending > 0 ? this.text('settings.danger.pending', { count: pending }) : '',
      ]
        .filter(Boolean)
        .join(' '),
      confirmLabel: this.text('settings.danger.continue'),
      danger: true,
    });
    if (!first) return false;
    const second = await this.confirmService.confirm({
      title: this.text('settings.danger.finalTitle'),
      message: this.text('settings.danger.finalMessage'),
      confirmLabel: this.text('settings.danger.delete'),
      requireText: this.text('settings.danger.word'),
      danger: true,
    });
    if (!second) return false;

    await firstValueFrom(this.http.delete<void>(ACCOUNT_URL));
    // Ab hier gibt es das Konto nicht mehr: Aufräumen darf scheitern, die App verlässt die Sitzung trotzdem
    for (const cleanup of [
      () => this.store.discardLocalData(),
      clearSessionStore,
      clearPersonalCaches,
    ])
      await cleanup().catch(() => undefined);
    this.leave();
    return true;
  }

  private async mirror(): Promise<ExportMirror | null> {
    const entry = await (await this.store.database()).meta.get(EXPORT_MIRROR_KEY);
    return (entry?.value as ExportMirror | undefined) ?? null;
  }

  private async storeMirror(exported: UserDataExport, full = true): Promise<void> {
    const localNames = new Set(this.locals.map((local) => local.section));
    const sections: ExportSections = Object.fromEntries(
      Object.entries(exported.sections).filter(([name]) => !localNames.has(name)),
    );
    // Typen lokaler Abschnitte, die nur der Server führt: aus dem vollständigen Export, sonst der letzte Stand
    const previous = full ? null : await this.mirror();
    for (const local of this.locals) {
      const source = full ? exported.sections : previous?.sections;
      const kept = Object.fromEntries(
        (local.mirrored ?? []).flatMap((type) => {
          const records = source?.[local.section]?.[type];
          return Array.isArray(records) && records.length > 0 ? [[type, records]] : [];
        }),
      );
      if (Object.keys(kept).length > 0) sections[local.section] = kept;
    }
    const mirror: ExportMirror = { at: this.now().toISOString(), sections };
    await (await this.store.database()).meta.put({ key: EXPORT_MIRROR_KEY, value: mirror });
  }

  private text(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

/** Präfix der App-Dateien im Service Worker (`sw.ts`); sie enthalten nichts Persönliches und bleiben. */
const APP_CACHE_PREFIX = 'gp-precache-';

/** Leert alle Caches außer den App-Dateien; API-Antworten cacht der Service Worker ohnehin nicht. */
async function clearPersonalCaches(): Promise<void> {
  if (typeof caches === 'undefined') return;
  const keys = await caches.keys();
  await Promise.all(
    keys.filter((key) => !key.startsWith(APP_CACHE_PREFIX)).map((key) => caches.delete(key)),
  );
}
