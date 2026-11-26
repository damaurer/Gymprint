import { DOCUMENT, Injectable, inject } from '@angular/core';

interface Entry {
  readonly id: number;
  readonly close: () => void;
  /** Steht schon in der Browser-Historie (siehe push). */
  inHistory: boolean;
}

/**
 * Stapel für alles, was die Zurück-Geste vor dem Seitenwechsel schließen soll (docs/04 §7):
 * Sheets und Dialoge (#35), später Detailbereich und Training (#36).
 *
 * Jeder Eintrag legt einen Eintrag in der Browser-Historie an (gleiche URL). Die Zurück-Geste
 * nimmt ihn wieder heraus und schließt das oberste Element. Schließt sich das Element auf anderem
 * Weg (Esc, Griff, Schaltfläche), räumt `release` den Historieneintrag mit history.back() auf.
 * Der Router sieht dabei dieselbe URL und navigiert nicht.
 *
 * history.back() wirkt erst später (popstate). Öffnet sich direkt danach das nächste Element
 * (Sheet schließt, Rückfrage öffnet), würde ein sofortiges pushState vor dem Zurückspringen landen
 * und die Historie stünde danach ohne Eintrag für das neue Element da. Neue Einträge warten deshalb,
 * bis alle eigenen history.back()-Aufrufe angekommen sind.
 */
@Injectable({ providedIn: 'root' })
export class BackStackService {
  private readonly window = inject(DOCUMENT).defaultView!;
  private readonly entries: Entry[] = [];
  private nextId = 0;
  /** Anzahl eigener history.back()-Aufrufe, deren popstate nichts schließen darf. */
  private ownBacks = 0;

  constructor() {
    this.window.addEventListener('popstate', () => this.onPopState());
  }

  get size(): number {
    return this.entries.length;
  }

  push(close: () => void): number {
    const id = this.nextId++;
    const entry: Entry = { id, close, inHistory: false };
    this.entries.push(entry);
    if (this.ownBacks === 0) this.pushHistory(entry);
    return id;
  }

  /**
   * Das Element hat sich selbst geschlossen. Mit `restoreHistory: false` bleibt der
   * Historieneintrag stehen, etwa wenn gerade eine Navigation läuft, die history.back() stören würde.
   */
  release(id: number, { restoreHistory = true } = {}): void {
    const index = this.entries.findIndex((entry) => entry.id === id);
    if (index < 0) return;
    const isTop = index === this.entries.length - 1;
    const [entry] = this.entries.splice(index, 1);
    if (restoreHistory && isTop && entry.inHistory) {
      this.ownBacks++;
      this.window.history.back();
    }
  }

  private onPopState(): void {
    if (this.ownBacks > 0) {
      this.ownBacks--;
      if (this.ownBacks === 0)
        this.entries.filter((e) => !e.inHistory).forEach((e) => this.pushHistory(e));
      return;
    }
    this.entries.pop()?.close();
  }

  private pushHistory(entry: Entry): void {
    this.window.history.pushState(
      { ...(this.window.history.state ?? {}), gpBackStack: entry.id },
      '',
    );
    entry.inHistory = true;
  }
}
