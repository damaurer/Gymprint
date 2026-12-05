import { DOCUMENT, Injectable, computed, effect, inject, signal, untracked } from '@angular/core';

import { ConnectivityService } from '../offline/connectivity.service';
import { DeviceSettingsService } from '../settings/device-settings.service';
import {
  VoicePackage,
  VoicePackageError,
  VoicePackageStore,
  VoiceProgress,
  packageSize,
} from './voice-package';

/**
 * Zustand des Sprachpakets auf diesem Gerät:
 * - `unknown`: noch nicht geprüft; `absent`: nicht geladen; `unavailable`: der Server stellt kein Modell bereit
 * - `waiting`: Download gewünscht, aber „nur im WLAN“ und keine WLAN-Verbindung bzw. offline
 * - `downloading`, `paused`, `ready`, `error`
 */
export type VoicePackageState =
  'unknown' | 'absent' | 'unavailable' | 'waiting' | 'downloading' | 'paused' | 'ready' | 'error';

/** Ausschnitt der Network Information API (fehlt in Safari und Firefox). */
interface NetworkInformation extends EventTarget {
  readonly type?: string;
}

/**
 * Laden, Pausieren, Fortsetzen und Löschen des Sprachpakets (FA-VOICE-06a, #73, ADR 0046). Der Download läuft im
 * Hintergrund der Seite, solange sie offen ist; nach einem Neustart setzt „Fortsetzen“ an den gespeicherten Stücken
 * an. „Nur im WLAN laden“ nutzt die Network Information API, wo vorhanden; ohne sie (iOS) entscheidet die Person.
 */
@Injectable({ providedIn: 'root' })
export class VoicePackageService {
  private readonly window = inject(DOCUMENT).defaultView;
  private readonly device = inject(DeviceSettingsService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly store = this.window?.caches
    ? new VoicePackageStore(this.window.caches, this.window.fetch.bind(this.window))
    : null;
  private readonly connection = (
    this.window?.navigator as { connection?: NetworkInformation } | undefined
  )?.connection;
  private readonly connectionType = signal(this.connection?.type);
  private abort: AbortController | null = null;
  /** Laufender Download; Löschen wartet auf sein Ende, damit danach nichts mehr in die Ablage schreibt. */
  private running: Promise<void> | null = null;

  readonly state = signal<VoicePackageState>('unknown');
  readonly progress = signal<VoiceProgress | null>(null);
  readonly error = signal<VoicePackageError['reason'] | null>(null);
  /** Paket des Servers (Größe für die Rückfrage); `null`, solange unbekannt. */
  readonly remote = signal<VoicePackage | null>(null);
  readonly installed = signal<VoicePackage | null>(null);
  /** Ob der Server eine neuere Fassung hat als die geladene. */
  readonly updateAvailable = computed(() => {
    const remote = this.remote();
    const installed = this.installed();
    return !!remote && !!installed && remote.version !== installed.version;
  });
  /** Größe für die Rückfrage in Bytes: noch zu ladende bzw. ganze Größe des Pakets. */
  readonly size = computed(() => {
    const remote = this.remote();
    return remote ? packageSize(remote) : null;
  });
  /** Ob das Gerät die Verbindungsart meldet; sonst kann „nur im WLAN“ nicht automatisch greifen. */
  readonly knowsConnectionType = this.connection?.type !== undefined;
  /** Ob gerade geladen werden darf. */
  readonly mayDownload = computed(() => {
    if (!this.connectivity.online()) return false;
    if (!this.device.voiceWifiOnly() || !this.knowsConnectionType) return true;
    const type = this.connectionType();
    return type === 'wifi' || type === 'ethernet';
  });

  constructor() {
    this.connection?.addEventListener('change', () =>
      this.connectionType.set(this.connection?.type),
    );
    void this.refresh();
    // Wartet der Download auf WLAN bzw. Netz, startet er von selbst, sobald es da ist
    effect(() => {
      if (this.mayDownload() && untracked(this.state) === 'waiting') void this.download();
    });
  }

  /** Liest den Stand im Gerät und, wenn online, das Paket des Servers. */
  async refresh(): Promise<void> {
    if (!this.store) {
      this.state.set('unavailable');
      return;
    }
    try {
      const installed = await this.store.installed();
      this.installed.set(installed);
      if (installed && this.state() === 'unknown') this.state.set('ready');
    } catch {
      // Cache gesperrt (privates Fenster): wie nicht geladen
    }
    if (this.connectivity.online()) {
      try {
        const remote = await this.store.remote();
        this.remote.set(remote);
        if (!remote && !this.installed()) this.state.set('unavailable');
        else if (remote && this.state() === 'unknown') {
          const stored = await this.store.stored(remote);
          this.progress.set({ loaded: stored, total: packageSize(remote) });
          this.state.set(stored > 0 ? 'paused' : 'absent');
        }
      } catch {
        // Ohne Verbindung bleibt der Stand im Gerät maßgeblich
      }
    }
    if (this.state() === 'unknown') this.state.set(this.installed() ? 'ready' : 'absent');
  }

  /** Startet oder setzt den Download fort (auch ein Update); wartet ggf. auf WLAN. */
  async download(): Promise<void> {
    if (!this.store || this.state() === 'downloading') return;
    this.error.set(null);
    if (!this.mayDownload()) {
      this.state.set('waiting');
      return;
    }
    this.state.set('downloading');
    const abort = new AbortController();
    this.abort = abort;
    const run = this.run(this.store, abort);
    this.running = run;
    await run;
    if (this.running === run) this.running = null;
  }

  private async run(store: VoicePackageStore, abort: AbortController): Promise<void> {
    try {
      const remote = (await store.remote()) ?? null;
      this.remote.set(remote);
      if (!remote) {
        this.state.set('unavailable');
        return;
      }
      // Dauerhafter Speicher, damit der Browser das Modell nicht bei Platzmangel löscht (docs/02 §4.3a)
      void this.window?.navigator.storage?.persist?.().catch(() => false);
      await store.download(remote, abort.signal, (progress) => this.progress.set(progress));
      this.installed.set(remote);
      // Neue Fassung, neue Messung: „zu langsam“ gilt nur für das Paket, mit dem gemessen wurde
      this.device.voiceTooSlow.set(false);
      this.state.set('ready');
    } catch (error) {
      // Ein abgebrochenes Update hat Dateien unter derselben URL womöglich schon ersetzt: Stand neu lesen
      if (this.installed()) this.installed.set(await store.installed().catch(() => null));
      if (abort.signal.aborted) {
        this.state.set(this.installed() ? 'ready' : 'paused');
      } else {
        this.error.set(error instanceof VoicePackageError ? error.reason : 'network');
        this.state.set(
          error instanceof VoicePackageError && error.reason === 'unavailable'
            ? 'unavailable'
            : 'error',
        );
      }
    } finally {
      if (this.abort === abort) this.abort = null;
    }
  }

  /** Pausiert den Download; Fortsetzen lädt nur den Rest. */
  pause(): void {
    if (this.state() === 'waiting') this.state.set(this.installed() ? 'ready' : 'paused');
    this.abort?.abort();
  }

  /** Löscht Modell und Laufzeit von diesem Gerät. */
  async remove(): Promise<void> {
    this.abort?.abort();
    await this.running;
    await this.store?.remove();
    this.device.voiceTooSlow.set(false);
    this.installed.set(null);
    this.progress.set(null);
    this.state.set(this.remote() || this.connectivity.online() ? 'absent' : 'unavailable');
  }
}
