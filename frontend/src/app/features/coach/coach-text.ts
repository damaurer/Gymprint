import {
  ChangeDetectionStrategy,
  Component,
  DOCUMENT,
  DestroyRef,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';

import { PreferencesService } from '../../core/preferences/preferences.service';
import { MarkdownView } from '../../shared/markdown/markdown-view';
import { closeOpenMarks, nextStep, revealSpeed } from './answer-reveal';

/**
 * Antwort des Trainers, die Wort für Wort erscheint (ADR 0074, Nachtrag). Was beim Erzeugen schon da ist (Verlauf,
 * Wiederaufnahme nach dem Neuladen), steht sofort ganz; nur was danach dazukommt, erscheint schrittweise. Mit
 * „Bewegung reduzieren“ erscheint jeder Teil sofort. Screenreader bekommen die fertige Antwort über den Live-Bereich
 * des Chats.
 */
@Component({
  selector: 'gp-coach-text',
  imports: [MarkdownView],
  template: `<gp-markdown links="coach" [source]="visible()" [headingLevel]="3" />`,
  styles: `
    :host {
      display: block;
    }

    :host(.blank) {
      display: none;
    }

    gp-markdown {
      max-width: none;
    }
  `,
  host: { '[class.blank]': '!visible()' },
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class CoachText {
  readonly source = input.required<string>();

  private readonly preferences = inject(PreferencesService);
  private readonly view = inject(DOCUMENT).defaultView;
  /** Gezeigter Anfang von {@link source}; `null` vor dem ersten Stand. */
  private readonly shown = signal<string | null>(null);
  private frame: number | null = null;
  private last = 0;
  /** Angesparte Wörter seit dem letzten Schritt. */
  private due = 0;

  protected readonly visible = computed(() => {
    const shown = this.shown() ?? '';
    return shown.length < this.source().length ? closeOpenMarks(shown) : shown;
  });

  constructor() {
    effect(() => {
      const source = this.source();
      untracked(() => {
        const shown = this.shown();
        // Erster Stand, ersetzter Text (Spiegel statt Strom) oder ohne Bewegung: sofort ganz
        if (shown === null || !source.startsWith(shown) || this.still()) {
          this.shown.set(source);
        } else if (shown.length < source.length && this.frame === null) {
          this.due = 1;
          this.last = this.view?.performance.now() ?? 0;
          this.schedule();
        }
      });
    });
    inject(DestroyRef).onDestroy(() => {
      if (this.frame !== null) this.view?.cancelAnimationFrame(this.frame);
    });
  }

  private still(): boolean {
    return (
      !this.view?.requestAnimationFrame ||
      this.preferences.reduceMotion() ||
      (this.view.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false)
    );
  }

  private schedule(): void {
    this.frame = this.view!.requestAnimationFrame((now) => this.advance(now));
  }

  private advance(now: number): void {
    this.frame = null;
    const source = this.source();
    let end = (this.shown() ?? '').length;
    if (end >= source.length) return;
    // Im Hintergrund ruhen die Bilder: Die lange Pause zählt mit, der Text ist bei der Rückkehr aufgeholt
    this.due += (Math.max(0, now - this.last) / 1000) * revealSpeed(source.length - end);
    this.last = now;
    if (this.due >= 1) {
      for (; this.due >= 1 && end < source.length; this.due--) end = nextStep(source, end);
      this.shown.set(source.slice(0, end));
    }
    if (end < source.length) this.schedule();
  }
}
