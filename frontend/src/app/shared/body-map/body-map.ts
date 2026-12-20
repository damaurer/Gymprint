import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  afterRenderEffect,
  input,
  signal,
  viewChildren,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { BODY_MAP_GROUPS, type MuscleRole } from '../../core/workout/trained-muscles';

/** Ansichten der Körperkarte; je Ansicht ein Bild `/body-map/<ansicht>.png` (ADR 0121). */
export const BODY_MAP_VIEWS = ['front', 'back'] as const;
export type BodyMapView = (typeof BODY_MAP_VIEWS)[number];

const WIDTH = 280;
const HEIGHT = 960;
/** Werte im Rotkanal neben den Muskelgruppen (1 bis 23): Körper ohne Muskelgruppe und Fuge zwischen Flächen. */
export const BODY_CODE = 30;
export const GAP_CODE = 31;

type Rgb = readonly [number, number, number];

/** Farben der Karte aus den Tokens `--gp-body-*`. */
export interface BodyMapColors {
  readonly base: Rgb;
  readonly muscle: Rgb;
  readonly line: Rgb;
  readonly primary: Rgb;
  readonly secondary: Rgb;
}

const loaded = new Map<BodyMapView, Promise<Uint8ClampedArray>>();

async function viewPixels(view: BodyMapView): Promise<Uint8ClampedArray> {
  const image = new Image();
  image.decoding = 'async';
  image.src = `/body-map/${view}.png`;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (!context) throw new Error('canvas');
  context.drawImage(image, 0, 0, WIDTH, HEIGHT);
  return context.getImageData(0, 0, WIDTH, HEIGHT).data;
}

/** Bild einer Ansicht einmal je Sitzung laden (der Service Worker hält es offline bereit). */
function cachedPixels(view: BodyMapView): Promise<Uint8ClampedArray> {
  let promise = loaded.get(view);
  if (!promise) {
    promise = viewPixels(view);
    // Fehlgeschlagenes Laden beim nächsten Mal erneut versuchen
    promise.catch(() => loaded.delete(view));
    loaded.set(view, promise);
  }
  return promise;
}

/** Farbe eines Tokens als RGB; der Canvas normalisiert jede CSS-Farbe zu `#rrggbb`. */
function rgb(context: CanvasRenderingContext2D, color: string): Rgb {
  context.fillStyle = '#000000';
  context.fillStyle = color;
  const match = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(context.fillStyle));
  return match
    ? [parseInt(match[1], 16), parseInt(match[2], 16), parseInt(match[3], 16)]
    : [128, 128, 128];
}

/**
 * Malt eine Ansicht: Rotkanal = Fläche, Grünkanal = Helligkeit für eine leichte Form der Muskeln. Hintergrund bleibt
 * durchsichtig, der Körper flach, Muskeln in ihrer Rolle (`roles` nach Fläche indiziert) oder neutral.
 */
export function paintBodyMap(
  source: Uint8ClampedArray,
  roles: readonly (MuscleRole | undefined)[],
  colors: BodyMapColors,
  out: Uint8ClampedArray,
): void {
  for (let i = 0; i < source.length; i += 4) {
    const code = source[i];
    if (code === 0) {
      out[i + 3] = 0;
      continue;
    }
    let color: Rgb;
    let light = 1;
    if (code === GAP_CODE) color = colors.line;
    else if (code === BODY_CODE) color = colors.base;
    else {
      const role = roles[code];
      color = role ? colors[role] : colors.muscle;
      light = (role ? 0.82 : 0.78) + (role ? 0.3 : 0.45) * (source[i + 1] / 255);
    }
    out[i] = Math.min(255, color[0] * light);
    out[i + 1] = Math.min(255, color[1] * light);
    out[i + 2] = Math.min(255, color[2] * light);
    out[i + 3] = 255;
  }
}

/**
 * Körperkarte von vorn und hinten (ADR 0121): flache Figur aus den Flächen der Muskelgruppen von Open Anatomy 3D (wie
 * die Clips, ADR 0118). Trainierte Muskeln sind farbig gefüllt, Hauptmuskeln kräftig, mitbeteiligte schwächer.
 * Die Bilder sind Schmuck (`aria-hidden`); den Inhalt muss die umgebende Seite als Text zeigen (Liste der Muskeln).
 * Ohne Bilder (Laden gescheitert) verschwindet die Karte ohne Lücke.
 */
@Component({
  selector: 'gp-body-map',
  imports: [TranslatePipe],
  template: `
    @if (!failed()) {
      <div class="map" data-testid="body-map">
        <div class="stage">
          @for (view of views; track view) {
            <canvas
              #canvas
              class="canvas"
              [attr.width]="width"
              [attr.height]="height"
              [attr.data-view]="view"
              aria-hidden="true"
            ></canvas>
          }
        </div>
        <div class="captions" aria-hidden="true">
          @for (view of views; track view) {
            <span class="caption">{{ 'bodyMap.' + view | translate }}</span>
          }
        </div>
      </div>
    }
  `,
  styles: `
    :host {
      display: block;
    }

    .map {
      display: grid;
      gap: var(--gp-space-1);
    }

    .stage,
    .captions {
      display: grid;
      grid-template-columns: 1fr 1fr;
      justify-items: center;
    }

    .stage {
      padding: var(--gp-space-4) var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-body-stage);
    }

    .canvas {
      display: block;
      width: 100%;
      max-width: 7.5rem;
      height: auto;
      aspect-ratio: 280 / 960;
    }

    .caption {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BodyMap {
  /** Rolle je Muskelgruppe (Schlüssel der Bibliothek); fehlende Gruppen bleiben neutral. */
  readonly highlights = input.required<ReadonlyMap<string, MuscleRole>>();

  protected readonly views = BODY_MAP_VIEWS;
  protected readonly width = WIDTH;
  protected readonly height = HEIGHT;
  protected readonly failed = signal(false);
  private readonly canvases = viewChildren<ElementRef<HTMLCanvasElement>>('canvas');
  private run = 0;

  constructor() {
    afterRenderEffect(() => {
      const highlights = this.highlights();
      const canvases = this.canvases().map((ref) => ref.nativeElement);
      if (canvases.length === 0) return;
      void this.paint(highlights, canvases, ++this.run);
    });
  }

  private async paint(
    highlights: ReadonlyMap<string, MuscleRole>,
    canvases: readonly HTMLCanvasElement[],
    run: number,
  ): Promise<void> {
    const roles: (MuscleRole | undefined)[] = [
      undefined,
      ...BODY_MAP_GROUPS.map((group) => highlights.get(group)),
    ];
    try {
      for (const canvas of canvases) {
        const context = canvas.getContext('2d');
        if (!context) return; // ohne Canvas (Tests, sehr alte Browser) bleibt die Fläche leer
        const source = await cachedPixels(canvas.dataset['view'] as BodyMapView);
        if (run !== this.run) return;
        const style = getComputedStyle(canvas);
        const token = (name: string) =>
          rgb(context, style.getPropertyValue(`--gp-body-${name}`).trim());
        const colors: BodyMapColors = {
          base: token('base'),
          muscle: token('muscle'),
          line: token('line'),
          primary: token('primary'),
          secondary: token('secondary'),
        };
        const target = context.createImageData(WIDTH, HEIGHT);
        paintBodyMap(source, roles, colors, target.data);
        context.putImageData(target, 0, 0);
      }
    } catch {
      if (run === this.run) this.failed.set(true);
    }
  }
}
