import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterRenderEffect,
  computed,
  inject,
  input,
} from '@angular/core';

import type { ExerciseMediaSubject } from '../../core/exercises/exercise-media';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { Icon } from '../../shared/icon/icon';

/** Längste Zeit, die ein Vorschaubild von selbst läuft; danach steht es (WCAG 2.2.2 ohne eigene Schaltfläche). */
export const THUMB_PLAY_MS = 5000;

/**
 * Kleines Vorschaubild der Ausführung in Listen (ADR 0118): Übungsauswahl und Planbearbeitung. Zeigt das Standbild aus
 * der Arbeitsphase und spielt den Clip, sobald es sichtbar wird, höchstens fünf Sekunden lang ab; mit Zeiger darüber
 * oder Fokus läuft er erneut. Bei „Bewegung reduzieren“ oder im Datensparmodus bleibt es beim Standbild. Rein
 * schmückend: Die umgebende Schaltfläche trägt den Namen und öffnet die große Ansicht (`HowToSheet`). Ohne Clip steht
 * ein neutrales Symbol in derselben Größe, damit die Liste nicht springt.
 */
@Component({
  selector: 'gp-exercise-thumb',
  imports: [Icon],
  template: `
    @if (media(); as m) {
      <video
        #video
        class="video"
        aria-hidden="true"
        [poster]="m.poster"
        [muted]="true"
        muted
        loop
        playsinline
        disablepictureinpicture
        preload="none"
        data-testid="exercise-thumb"
      >
        <source [src]="m.webm" type="video/webm; codecs=vp9" />
        <source [src]="m.video" type="video/mp4" />
      </video>
    } @else {
      <gp-icon name="eye" class="none" data-testid="exercise-thumb-none" />
    }
  `,
  styles: `
    :host {
      display: grid;
      flex: none;
      place-items: center;
      width: var(--gp-thumb-size, 3.5rem);
      aspect-ratio: 1;
      overflow: hidden;
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-bg);
    }

    .video {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .none {
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: {
    '(pointerenter)': 'replay()',
    '(focusin)': 'replay()',
  },
})
export class ExerciseThumb {
  private readonly service = inject(ExerciseMediaService);
  private readonly host = inject(ElementRef<HTMLElement>);

  /** Übung: Slug, Bewegungsmuster und Gerät wie bei `gp-exercise-media`. */
  readonly exercise = input.required<ExerciseMediaSubject>();

  protected readonly media = computed(() => this.service.media(this.exercise()));

  private observer: IntersectionObserver | null = null;
  private timer: ReturnType<typeof setTimeout> | null = null;
  private played = false;

  constructor() {
    afterRenderEffect(() => {
      this.media();
      this.played = false;
      this.observe(this.video());
    });
    inject(DestroyRef).onDestroy(() => {
      this.observer?.disconnect();
      this.stopTimer();
    });
  }

  /** Erneut abspielen (Zeiger oder Fokus auf der Zeile). */
  protected replay(): void {
    const element = this.video();
    if (element) this.play(element);
  }

  private video(): HTMLVideoElement | null {
    return (this.host.nativeElement as HTMLElement).querySelector('video');
  }

  private observe(element: HTMLVideoElement | null): void {
    this.observer?.disconnect();
    this.observer = null;
    if (!element) return;
    const Observer: typeof IntersectionObserver | undefined =
      this.host.nativeElement.ownerDocument.defaultView?.IntersectionObserver;
    if (!Observer) return;
    this.observer = new Observer(
      (entries: IntersectionObserverEntry[]) => {
        const visible = entries.at(-1)?.isIntersecting ?? false;
        // Einmal beim Erscheinen; außerhalb des Sichtbereichs anhalten
        if (visible && !this.played) this.play(element);
        else if (!visible) this.stop(element);
      },
      { threshold: 0.5 },
    );
    this.observer.observe(element);
  }

  private play(element: HTMLVideoElement): void {
    if (!this.service.autoplay()) return;
    this.played = true;
    element.muted = true;
    element.currentTime = 0;
    element.play()?.catch(() => undefined);
    this.stopTimer();
    this.timer = setTimeout(() => this.stop(element), THUMB_PLAY_MS);
  }

  private stop(element: HTMLVideoElement): void {
    this.stopTimer();
    element.pause();
  }

  private stopTimer(): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
  }
}
