import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterRenderEffect,
  computed,
  inject,
  input,
  signal,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { ExerciseMediaSubject } from '../../core/exercises/exercise-media';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';

/**
 * Animation einer Übung (ADR 0118): stummer Clip als Endlosschleife mit Standbild als Platzhalter. Startet nur, wenn
 * er sichtbar ist, und hält außerhalb des Sichtbereichs an. Bei „Bewegung reduzieren“ oder „Datensparmodus“ zeigt er
 * nur das Standbild und startet erst auf Wunsch. Die Schaltfläche hält jeden Clip an (WCAG 2.2.2). Hat die Übung keinen
 * eigenen Clip, zeigt sie den Musterclip ihres Bewegungsmusters mit Hinweis darunter; nur ohne Manifest steht an der
 * Stelle ein kurzer Hinweis, ohne Lücke im Layout. `compact` (Training) zeigt nur den kleinen Clip ohne Hinweise.
 */
@Component({
  selector: 'gp-exercise-media',
  imports: [Button, Icon, TranslatePipe],
  template: `
    @if (media(); as m) {
      <figure class="media" data-testid="exercise-media" [class.compact]="compact()">
        <div class="frame">
          <video
            #video
            class="video"
            [poster]="m.poster"
            [muted]="true"
            [attr.aria-label]="'exercises.media.videoLabel' | translate: { name: name() }"
            loop
            muted
            playsinline
            disablepictureinpicture
            [attr.preload]="autoplay ? 'auto' : 'none'"
            (play)="playing.set(true)"
            (pause)="playing.set(false)"
            (error)="failed.set(true)"
          >
            <source [src]="m.webm" type="video/webm; codecs=vp9" />
            <source [src]="m.video" type="video/mp4" (error)="failed.set(true)" />
          </video>
          @if (!failed()) {
            <button
              gpButton="icon"
              type="button"
              class="toggle"
              data-testid="exercise-media-toggle"
              [attr.aria-label]="
                (playing() ? 'exercises.media.pause' : 'exercises.media.play') | translate
              "
              (click)="toggle()"
            >
              <gp-icon [name]="playing() ? 'pause' : 'play'" />
            </button>
          }
        </div>
        @if (compact()) {
          <!-- Im Training reicht der Clip; Hinweise stehen in der großen Ansicht -->
        } @else if (failed()) {
          <figcaption class="hint" role="status">
            {{ 'exercises.media.unavailable' | translate }}
          </figcaption>
        } @else if (m.pattern) {
          <figcaption class="hint" data-testid="exercise-media-pattern">
            {{
              'exercises.media.pattern'
                | translate
                  : {
                      pattern:
                        'exercises.value.movementPattern.' + exercise().movementPattern | translate,
                    }
            }}
          </figcaption>
        }
      </figure>
    } @else if (service.loaded() && !compact()) {
      <p class="missing" data-testid="exercise-media-missing">
        <gp-icon name="eye" class="missing-icon" />
        <span>{{ 'exercises.media.missing' | translate }}</span>
      </p>
    }
  `,
  styles: `
    :host {
      display: block;
    }

    /* Kleiner Clip neben der Übung im Training (ADR 0118) */
    :host(.compact) {
      flex: none;
      width: 9rem;
    }

    .media {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .frame {
      position: relative;
      width: 100%;
      max-width: 28rem;
      aspect-ratio: 1;
      overflow: hidden;
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-bg);
    }

    .video {
      display: block;
      width: 100%;
      height: 100%;
      object-fit: cover;
    }

    .compact .frame {
      max-width: none;
    }

    .toggle {
      position: absolute;
      right: var(--gp-space-2);
      bottom: var(--gp-space-2);
      background: var(--gp-color-surface);
    }

    .hint,
    .missing {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .missing {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
      padding: var(--gp-space-3) var(--gp-space-4);
      border: 1px dashed var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
    }

    .missing-icon {
      flex: none;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { '[class.compact]': 'compact()' },
})
export class ExerciseMediaView {
  protected readonly service = inject(ExerciseMediaService);
  private readonly host = inject(ElementRef<HTMLElement>);

  /** Übung: Slug (`ex-squat`), Bewegungsmuster und Gerät für den Musterclip. */
  readonly exercise = input.required<ExerciseMediaSubject>();
  /** Name der Übung für Screenreader. */
  readonly name = input.required<string>();
  /** Nur der Clip ohne Hinweise, für enge Stellen wie das Training. */
  readonly compact = input(false);

  protected readonly media = computed(() => this.service.media(this.exercise()));
  protected readonly playing = signal(false);
  protected readonly failed = signal(false);
  protected readonly autoplay = this.service.autoplay();

  private readonly video = viewChild<ElementRef<HTMLVideoElement>>('video');
  /** Ob die Person den Clip selbst angehalten hat; dann startet ihn auch das Scrollen nicht wieder. */
  private stoppedByUser = !this.autoplay;
  private observer: IntersectionObserver | null = null;
  private loadedSource: string | null = null;

  constructor() {
    // Neuer Clip (andere Übung im Detailbereich): Zustand zurücksetzen und Sichtbarkeit neu beobachten
    afterRenderEffect(() => {
      const element = this.video()?.nativeElement;
      const source = this.media()?.webm ?? null;
      this.failed.set(false);
      // Geänderte <source>-Elemente lädt der Browser erst nach load() (Detailbereich bleibt beim Wechsel stehen)
      if (element && this.loadedSource !== null && source !== this.loadedSource) element.load();
      this.loadedSource = source;
      this.observe(element);
    });
    inject(DestroyRef).onDestroy(() => this.observer?.disconnect());
  }

  protected toggle(): void {
    const element = this.video()?.nativeElement;
    if (!element) return;
    if (element.paused) {
      this.stoppedByUser = false;
      this.start(element);
    } else {
      this.stoppedByUser = true;
      element.pause();
    }
  }

  private observe(element: HTMLVideoElement | undefined): void {
    this.observer?.disconnect();
    this.observer = null;
    if (!element) return;
    const Observer: typeof IntersectionObserver | undefined =
      this.host.nativeElement.ownerDocument.defaultView?.IntersectionObserver;
    if (!Observer) {
      if (!this.stoppedByUser) this.start(element);
      return;
    }
    const observer = new Observer(
      (entries: IntersectionObserverEntry[]) => {
        const visible = entries.at(-1)?.isIntersecting ?? false;
        if (visible && !this.stoppedByUser) this.start(element);
        else if (!visible) element.pause();
      },
      { threshold: 0.25 },
    );
    observer.observe(element);
    this.observer = observer;
  }

  private start(element: HTMLVideoElement): void {
    element.muted = true;
    // Abspielen kann der Browser verweigern (z. B. Energiesparmodus); dann bleibt das Standbild mit Schaltfläche
    element.play()?.catch(() => this.playing.set(false));
  }
}
