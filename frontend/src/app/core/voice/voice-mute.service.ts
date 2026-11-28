import { Injectable, signal } from '@angular/core';

/**
 * Eigene Töne und Ansagen melden, damit die Spracherkennung sich nicht selbst hört (docs/02 §4.3a, #73). Wer einen Ton
 * spielt, ruft `muteFor` mit seiner Dauer; die Erkennung wertet so lange nichts aus.
 */
@Injectable({ providedIn: 'root' })
export class VoiceMuteService {
  /** Zeitpunkt (performance.now) und Dauer der letzten Meldung; jede Meldung ist ein neues Objekt. */
  readonly muted = signal<{ readonly ms: number } | null>(null);

  /** Nachhall und Verzögerung der Ausgabe kommen dazu. */
  muteFor(ms: number): void {
    this.muted.set({ ms: ms + 300 });
  }

  /** Der eigene Ton ist vorzeitig beendet (Vorlesen gestoppt, #114): sofort wieder auswerten. */
  unmute(): void {
    this.muted.set({ ms: 0 });
  }
}
