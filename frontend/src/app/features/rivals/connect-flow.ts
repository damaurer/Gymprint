import { DOCUMENT, Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { Router } from '@angular/router';

import { BackStackService } from '../../core/navigation/back-stack.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { AFTER_CONNECT } from '../../core/rivals/rival';
import {
  CONFIRM_WINDOW_MS,
  PAIRING_POLL_MS,
  type Pairing,
  type PairingDisplay,
  type PairingErrorKind,
  type PairingNotice,
  TOKEN_PREFETCH_MS,
  TOKEN_ROTATION_MS,
  isDisplayEnded,
  localDeadlines,
  serverClockOffset,
  pairingErrorKind,
  pairingLink,
  retryAfterSeconds,
} from '../../core/rivals/rival-pairing';
import { PairingStreamError, RivalPairingService } from '../../core/rivals/rival-pairing.service';
import { type QrPath, qrPath } from '../../core/rivals/qr';
import { WakeLockService } from '../../core/workout/wake-lock.service';

export type ConnectTab = 'show' | 'scan';
export type ScanView = 'start' | 'camera' | 'code';

/**
 * Zustand der eigenen Anzeige (Artboards `Verbinden`, `VerbindenPausiert`): `waiting` bis der Ereignisstrom offen ist
 * und der erste Code da ist, `visible`, `hidden` (App im Hintergrund, verdeckt oder Strom weg: „Antippen zum
 * Anzeigen“), `paused` (5 Minuten ohne Scan), `limited` (zu oft angezeigt, 429), `failed`, `scanned` (jemand hat
 * eingelöst; der Code wechselt nicht weiter und bleibt unter dem Sheet ausgeblendet).
 */
export type DisplayState =
  'waiting' | 'visible' | 'hidden' | 'paused' | 'limited' | 'failed' | 'scanned';

/** Wie der Vorgang begann; bestimmt die Handlung bei „Code abgelaufen“. */
export type PairingVia = 'display' | 'qr' | 'code' | 'link';

export type PairingPhase = 'confirm' | 'waiting' | 'success' | 'error';

/** Inhalt des Sheets (`VerbindenBestaetigen`, `VerbindenWarten`, `VerbindenErfolg`, `VerbindenFehler`). */
export interface PairingView {
  readonly pairingId: string | null;
  readonly name: string | null;
  readonly via: PairingVia;
  readonly phase: PairingPhase;
  readonly error: PairingErrorKind | null;
  /** Ende der 2 Minuten in der Uhr des Geräts. */
  readonly deadlineAt: number;
  readonly busy: boolean;
}

/** Nach dem Erfolg geht es kurz danach von selbst weiter. */
export const SUCCESS_DELAY_MS = 2_500;
/**
 * Meldet der Server „nicht verbunden“ so knapp vor oder nach dem Ende der 2 Minuten, war es die Frist (der Server
 * verwirft den Vorgang eine halbe Sekunde nach der Frist und meldet beiden nur `not-connected`).
 */
const DEADLINE_SLACK_MS = 2_000;
/** Wartezeiten bis zum erneuten Öffnen des Ereignisstroms. */
const RECONNECT_DELAYS = [500, 1_000, 2_000, 5_000, 10_000];

/**
 * Ablauf des Verbindens auf dem Bildschirm `/rivals/connect` (#117, ADR 0090), je Bildschirm eine Instanz. Hält den
 * Ereignisstrom offen, wechselt den eigenen Code alle 10 Sekunden (neuer Token 2 Sekunden vorher, Tausch ohne
 * Flackern), blendet ihn aus, sobald die App nicht im Vordergrund ist, löst Token und Zahlencode ein und führt den
 * Vorgang durch Bestätigen, Warten, Erfolg oder Fehler. Der Code erscheint nur, solange der Strom offen ist, damit ein
 * Scan nie unbemerkt bleibt; fehlt ein Ereignis, liest der Ablauf den Stand nach.
 */
@Injectable()
export class ConnectFlow {
  private readonly api = inject(RivalPairingService);
  private readonly router = inject(Router);
  private readonly wakeLock = inject(WakeLockService);
  private readonly device = inject(DeviceSettingsService);
  private readonly backStack = inject(BackStackService);
  private readonly origin = inject(DOCUMENT).location.origin;

  readonly tab = signal<ConnectTab>('show');
  readonly scanView = signal<ScanView>('start');
  /** Neue Eingabe des Zahlencodes nach einem Fehler (leert die Felder). */
  readonly codeAttempt = signal(0);

  readonly streamOpen = signal(false);
  readonly display = signal<DisplayState>('waiting');
  /** Aktueller QR-Code; wechselt nur als Ganzes. */
  readonly qr = signal<QrPath | null>(null);
  /** Zählt die Wechsel; der Ring beginnt mit jedem Wechsel neu. */
  readonly cycle = signal(0);
  readonly code = signal<string | null>(null);
  readonly codeEndsAt = signal(0);
  readonly retryAfter = signal<number | null>(null);
  readonly pairing = signal<PairingView | null>(null);
  /** Uhr für Restzeiten, tickt jede Viertelsekunde. */
  readonly now = signal(Date.now());

  readonly codeRemaining = computed(() => Math.max(0, this.codeEndsAt() - this.now()));
  readonly pairingRemaining = computed(() =>
    Math.max(0, (this.pairing()?.deadlineAt ?? 0) - this.now()),
  );

  private alive = false;
  /** Der Ereignisstrom wird gelesen oder neu aufgebaut (nach einer Ablehnung 4xx nicht mehr). */
  private listening = false;
  private abort: AbortController | null = null;
  /** Die Person möchte ihren Code sehen (Reiter „Meinen Code zeigen“, sichtbar, nicht pausiert). */
  private wanted = false;
  private displayId: string | null = null;
  private displayEndsAt = 0;
  /** Server-Uhr minus Geräte-Uhr, aus der ersten Antwort der Anzeige. */
  private clockOffset = 0;
  private pending: { display: PairingDisplay; qr: QrPath } | null = null;
  private timers: ReturnType<typeof setTimeout>[] = [];
  private clock: ReturnType<typeof setInterval> | null = null;
  private poll: ReturnType<typeof setInterval> | null = null;
  private successTimer: ReturnType<typeof setTimeout> | null = null;
  /** Erhöht sich mit jeder neuen Anzeige; ältere Antworten werden verworfen. */
  private generation = 0;

  constructor() {
    effect(() => {
      const visible = this.display() === 'visible';
      untracked(() => (visible ? this.wakeLock.acquire() : this.wakeLock.release()));
    });
  }

  // --- Lebenszyklus

  start(): void {
    if (this.alive) return;
    this.alive = true;
    this.clock = setInterval(() => this.tick(), 250);
    void this.listen();
  }

  stop(): void {
    // Bildschirm verlassen, während das Sheet offen ist: wie „Abbrechen“, sonst wartet die Gegenseite 2 Minuten
    const current = this.pairing();
    if (current?.pairingId && (current.phase === 'confirm' || current.phase === 'waiting')) {
      void this.api.decline(current.pairingId).catch(() => undefined);
    }
    this.alive = false;
    this.abort?.abort();
    this.endDisplay();
    this.wakeLock.release();
    this.stopPoll();
    if (this.clock) clearInterval(this.clock);
    if (this.successTimer) clearTimeout(this.successTimer);
    this.clock = null;
  }

  // --- Reiter

  selectTab(tab: ConnectTab): void {
    if (this.tab() === tab) return;
    this.tab.set(tab);
    if (tab === 'show') {
      this.scanView.set('start');
      this.showCode();
    } else {
      this.wanted = false;
      this.endDisplay();
      if (this.display() !== 'scanned') this.display.set('waiting');
    }
  }

  // --- Eigener Code

  /** Code zeigen (Voreinstellung, „Antippen zum Anzeigen“ oder „… zum Fortsetzen“). */
  showCode(): void {
    if (!this.alive || this.pairing()) return;
    this.wanted = true;
    this.retryAfter.set(null);
    this.display.set('waiting');
    if (this.streamOpen()) void this.begin();
    // Hat der Server den Strom abgelehnt (z. B. Modus kurz aus), versucht Antippen es neu
    else if (!this.listening) void this.listen();
  }

  /** App im Hintergrund, verdeckt oder Strom weg: Code weg, Token sofort ungültig. */
  hideCode(): void {
    const state = this.display();
    if (state !== 'visible' && state !== 'waiting') return;
    const wasWanted = this.wanted;
    this.endDisplay();
    if (wasWanted && this.tab() === 'show') this.display.set('hidden');
  }

  private async begin(): Promise<void> {
    const generation = ++this.generation;
    this.clearTimers();
    try {
      const display = await this.api.startDisplay();
      const receivedAt = Date.now();
      const qr = await qrPath(pairingLink(this.origin, display.token));
      if (generation !== this.generation || !this.wanted) {
        this.api.stopDisplay(display.displayId);
        return;
      }
      this.displayId = display.displayId;
      this.clockOffset = serverClockOffset(display, receivedAt);
      this.show(display, qr);
    } catch (error) {
      if (generation !== this.generation) return;
      this.failDisplay(error);
    }
  }

  private show(display: PairingDisplay, qr: QrPath): void {
    const deadlines = localDeadlines(display, this.clockOffset);
    if (display.code) this.code.set(display.code);
    this.codeEndsAt.set(deadlines.codeEndsAt);
    this.displayEndsAt = deadlines.displayEndsAt;
    this.qr.set(qr);
    this.cycle.update((n) => n + 1);
    this.display.set('visible');
    this.pending = null;
    const generation = this.generation;
    this.later(() => void this.prefetch(generation), TOKEN_ROTATION_MS - TOKEN_PREFETCH_MS);
    this.later(() => this.rotate(generation), TOKEN_ROTATION_MS);
  }

  private async prefetch(generation: number): Promise<void> {
    if (!this.displayId || generation !== this.generation) return;
    try {
      const display = await this.api.nextToken(this.displayId);
      const qr = await qrPath(pairingLink(this.origin, display.token));
      if (generation !== this.generation || this.display() !== 'visible') return;
      this.pending = { display, qr };
      // Ein neuer Zahlencode gilt sofort (der Server verwirft den bisherigen schon jetzt), der QR-Code erst beim Wechsel
      if (display.code) {
        this.code.set(display.code);
        this.codeEndsAt.set(localDeadlines(display, this.clockOffset).codeEndsAt);
      }
      // Kam der Token erst nach dem geplanten Wechsel, gleich tauschen (der alte gilt noch 5 Sekunden)
      if (this.overdue) this.rotate(generation);
    } catch (error) {
      if (generation !== this.generation) return;
      this.failDisplay(error);
    }
  }

  private overdue = false;

  private rotate(generation: number): void {
    if (generation !== this.generation || this.display() !== 'visible') return;
    const next = this.pending;
    if (!next) {
      this.overdue = true;
      return;
    }
    this.overdue = false;
    this.clearTimers();
    this.show(next.display, next.qr);
  }

  private failDisplay(error: unknown): void {
    const ended = isDisplayEnded(error);
    this.endDisplay(!ended);
    if (ended) {
      this.display.set('paused');
      return;
    }
    const kind = pairingErrorKind(error);
    if (kind === 'rateLimited') {
      this.retryAfter.set(retryAfterSeconds(error));
      this.display.set('limited');
    } else {
      this.display.set('failed');
    }
  }

  /** Anzeige beenden; `notify` sagt dem Server Bescheid (Token sofort ungültig). */
  private endDisplay(notify = true): void {
    this.wanted = false;
    this.generation++;
    this.clearTimers();
    this.pending = null;
    this.overdue = false;
    if (this.displayId && notify) this.api.stopDisplay(this.displayId);
    this.displayId = null;
    this.qr.set(null);
  }

  private later(work: () => void, ms: number): void {
    this.timers.push(setTimeout(work, ms));
  }

  private clearTimers(): void {
    this.timers.forEach(clearTimeout);
    this.timers = [];
  }

  private tick(): void {
    const now = Date.now();
    this.now.set(now);
    // Nach 5 Minuten ohne Scan pausiert die Anzeige (der Server lehnt weitere Token ohnehin ab)
    if (this.display() === 'visible' && this.displayEndsAt && now >= this.displayEndsAt) {
      this.endDisplay(false);
      this.display.set('paused');
    }
  }

  // --- Ereignisstrom

  private async listen(): Promise<void> {
    if (this.listening) return;
    this.listening = true;
    try {
      await this.read();
    } finally {
      this.listening = false;
    }
  }

  private async read(): Promise<void> {
    let attempt = 0;
    while (this.alive) {
      this.abort = new AbortController();
      try {
        for await (const item of this.api.events(this.abort.signal)) {
          if (item.type === 'open') {
            attempt = 0;
            this.streamOpen.set(true);
            if (this.wanted && this.display() === 'waiting') void this.begin();
            continue;
          }
          this.onNotice(item);
        }
      } catch (error) {
        if (!this.alive) return;
        // Modus aus oder Einwilligung weg: nichts mehr zu verbinden
        if (error instanceof PairingStreamError && error.status >= 400 && error.status < 500) {
          this.streamOpen.set(false);
          const shown = this.display() === 'visible' || this.display() === 'waiting';
          this.hideCode();
          if (shown && this.tab() === 'show') this.display.set('failed');
          return;
        }
      }
      if (!this.alive) return;
      this.streamOpen.set(false);
      this.hideCode();
      await new Promise((resolve) =>
        setTimeout(resolve, RECONNECT_DELAYS[Math.min(attempt++, RECONNECT_DELAYS.length - 1)]),
      );
    }
  }

  private onNotice(notice: PairingNotice): void {
    const current = this.pairing();
    if (notice.type === 'scanned') {
      if (current && current.phase !== 'error') return;
      this.wanted = false;
      this.endDisplay(false);
      this.display.set('scanned');
      this.open({
        pairingId: notice.pairingId,
        name: notice.name ?? null,
        via: 'display',
        phase: 'confirm',
      });
      return;
    }
    if (!current || current.pairingId !== notice.pairingId) return;
    if (notice.type === 'connected') this.succeed();
    else if (notice.type === 'not-connected' && current.phase !== 'success')
      this.fail('notConnected');
  }

  // --- Vorgang

  /** QR-Token (Kamera, Link) oder Zahlencode einlösen. */
  async redeem(secret: { token: string } | { code: string }, via: PairingVia): Promise<void> {
    if (this.pairing()?.busy) return;
    this.pairing.set({
      pairingId: null,
      name: null,
      via,
      phase: 'confirm',
      error: null,
      deadlineAt: 0,
      busy: true,
    });
    try {
      const pairing = await this.api.redeem(secret);
      this.open({ pairingId: pairing.pairingId, name: pairing.name, via, phase: 'confirm' });
    } catch (error) {
      this.fail(pairingErrorKind(error), via);
    }
  }

  /** „Verbinden“ im Sheet. */
  async confirm(): Promise<void> {
    const current = this.pairing();
    if (!current?.pairingId || current.busy || current.phase !== 'confirm') return;
    this.patch({ busy: true });
    try {
      const pairing = await this.api.confirm(current.pairingId);
      this.apply(pairing, true);
    } catch (error) {
      // Schon verworfen (die Gegenseite hat abgebrochen): für diese Person „Nicht verbunden“
      const kind = pairingErrorKind(error);
      this.fail(kind === 'unavailable' ? 'notConnected' : kind);
    }
  }

  /** „Abbrechen“ im Sheet (auch Schließen, Zurück, Hintergrund): zieht die Zustimmung zurück. */
  async cancel(): Promise<void> {
    const current = this.pairing();
    this.close();
    // Zahlencode-Felder wieder leer
    if (current?.via === 'code') this.codeAttempt.update((n) => n + 1);
    if (current?.pairingId && (current.phase === 'confirm' || current.phase === 'waiting'))
      await this.api.decline(current.pairingId).catch(() => undefined);
  }

  /** Handlung im Fehler-Sheet: „Neu scannen“, „Neu eingeben“, „Noch einmal versuchen“ oder „Schließen“. */
  retry(): void {
    const current = this.pairing();
    this.close();
    if (!current) return;
    if (current.via === 'display') return;
    this.tab.set('scan');
    this.codeAttempt.update((n) => n + 1);
    if (current.error === 'expired' && current.via === 'qr') this.scanView.set('camera');
    else if (current.via === 'code') this.scanView.set('code');
    else this.scanView.set('start');
  }

  /**
   * Nach dem Erfolg weiter (Übersicht ab #120, bis dahin die Einstellungen). Erst schließt das Sheet seinen Eintrag
   * im Verlauf, sonst nähme dessen `history.back()` die Navigation zurück.
   */
  async finish(): Promise<void> {
    if (this.successTimer) clearTimeout(this.successTimer);
    this.successTimer = null;
    if (!this.pairing()) return;
    this.pairing.set(null);
    await new Promise((resolve) => setTimeout(resolve));
    await this.backStack.beforeNavigation();
    await this.router.navigateByUrl(AFTER_CONNECT);
  }

  /** Sheet zu: zurück zum eigenen Code bzw. zum Scannen. */
  private close(): void {
    const current = this.pairing();
    this.stopPoll();
    this.pairing.set(null);
    if (current?.phase === 'success') return;
    if (this.tab() === 'show' && this.alive) this.showCode();
  }

  private open(view: Pick<PairingView, 'pairingId' | 'name' | 'via' | 'phase'>): void {
    this.pairing.set({
      ...view,
      error: null,
      deadlineAt: Date.now() + CONFIRM_WINDOW_MS,
      busy: false,
    });
    this.startPoll();
  }

  private apply(pairing: Pairing, own = false): void {
    if (pairing.state === 'connected') this.succeed();
    else if (pairing.state === 'not_connected') this.fail('notConnected');
    else if (pairing.state === 'expired') this.fail('deadline');
    else if (own || pairing.confirmed) this.patch({ phase: 'waiting', busy: false });
  }

  private succeed(): void {
    const current = this.pairing();
    if (!current || current.phase === 'success') return;
    this.stopPoll();
    this.patch({ phase: 'success', busy: false, error: null });
    this.device.vibrate([40, 60, 40]);
    this.successTimer = setTimeout(() => void this.finish(), SUCCESS_DELAY_MS);
  }

  private fail(error: PairingErrorKind, via?: PairingVia): void {
    this.stopPoll();
    const current = this.pairing();
    // Frist vorbei: „Zeit abgelaufen – noch einmal versuchen“ statt „Nicht verbunden“
    if (
      error === 'notConnected' &&
      current?.deadlineAt &&
      Date.now() >= current.deadlineAt - DEADLINE_SLACK_MS
    ) {
      error = 'deadline';
    }
    this.pairing.set({
      pairingId: current?.pairingId ?? null,
      name: current?.name ?? null,
      via: via ?? current?.via ?? 'display',
      phase: 'error',
      error,
      deadlineAt: 0,
      busy: false,
    });
  }

  private patch(changes: Partial<PairingView>): void {
    this.pairing.update((current) => (current ? { ...current, ...changes } : current));
  }

  /** Stand nachlesen, falls ein Ereignis fehlt (Strom kurz weg, zweite Instanz). */
  private startPoll(): void {
    this.stopPoll();
    this.poll = setInterval(() => void this.check(), PAIRING_POLL_MS);
  }

  private stopPoll(): void {
    if (this.poll) clearInterval(this.poll);
    this.poll = null;
  }

  private async check(): Promise<void> {
    const current = this.pairing();
    if (!current?.pairingId || current.busy) return;
    if (current.phase !== 'confirm' && current.phase !== 'waiting') return;
    try {
      const pairing = await this.api.get(current.pairingId);
      if (this.pairing()?.pairingId !== pairing.pairingId) return;
      this.apply(pairing);
    } catch {
      // Nächster Versuch beim nächsten Takt
    }
  }
}
