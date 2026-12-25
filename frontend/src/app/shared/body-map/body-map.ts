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

/** Ansichten der Körperkarte; je Ansicht `/body-map/<ansicht>.webp` und `<ansicht>-ids.png` (ADR 0121). */
export const BODY_MAP_VIEWS = ['front', 'back'] as const;
export type BodyMapView = (typeof BODY_MAP_VIEWS)[number];

const WIDTH = 500;
const HEIGHT = 960;
/** Deckkraft der Farbe über der Schattierung: Hauptmuskel kräftig, mitbeteiligt schwächer (wie in den Clips). */
const STRENGTH: Record<MuscleRole, number> = { primary: 0.9, secondary: 0.6 };

type Rgb = readonly [number, number, number];

/** Farben der Rollen aus den Tokens `--gp-body-primary` und `--gp-body-secondary`. */
export type BodyMapColors = Readonly<Record<MuscleRole, Rgb>>;

interface ViewPixels {
  readonly shade: Uint8ClampedArray;
  readonly ids: Uint8ClampedArray;
}

const loaded = new Map<BodyMapView, Promise<ViewPixels>>();

async function pixels(src: string): Promise<Uint8ClampedArray> {
  const image = new Image();
  image.decoding = 'async';
  image.src = src;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = WIDTH;
  canvas.height = HEIGHT;
  const context = canvas.getContext('2d', { willReadFrequently: true });
  if (!context) throw new Error('canvas');
  context.drawImage(image, 0, 0, WIDTH, HEIGHT);
  return context.getImageData(0, 0, WIDTH, HEIGHT).data;
}

/** Bilder einer Ansicht einmal je Sitzung laden (der Service Worker hält sie offline bereit). */
function viewPixels(view: BodyMapView): Promise<ViewPixels> {
  let promise = loaded.get(view);
  if (!promise) {
    promise = Promise.all([
      pixels(`/body-map/${view}.webp`),
      pixels(`/body-map/${view}-ids.png`),
    ]).then(([shade, ids]) => ({ shade, ids }));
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
    : [255, 255, 255];
}

/**
 * Färbt die Muskelgruppen einer Ansicht über der gerenderten Figur ein: Helligkeit aus der Schattierung, Farbe aus dem
 * Token der Rolle. `roles` ist nach dem Wert der ID-Karte indiziert (0 = keine Fläche); Durchsichtigkeit bleibt.
 */
export function paintBodyMap(
  shade: Uint8ClampedArray,
  ids: Uint8ClampedArray,
  roles: readonly (MuscleRole | undefined)[],
  colors: BodyMapColors,
  out: Uint8ClampedArray,
): void {
  out.set(shade);
  for (let i = 0; i < ids.length; i += 4) {
    const role = roles[ids[i]];
    if (!role) continue;
    const strength = STRENGTH[role];
    const color = colors[role];
    const light = 0.25 + (1.4 * (shade[i] + shade[i + 1] + shade[i + 2])) / 765;
    for (let c = 0; c < 3; c++)
      out[i + c] = shade[i + c] * (1 - strength) + Math.min(255, color[c] * light) * strength;
  }
}

/**
 * Körperkarte von vorn und hinten (ADR 0121): gerenderte Figur aus Open Anatomy 3D mit Helm wie in den Clips (ADR 0118),
 * Arme abgespreizt. Trainierte Muskeln färbt der Client über die ID-Karte ein, Hauptmuskeln kräftig, mitbeteiligte
 * schwächer.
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
      max-width: 12rem;
      height: auto;
      aspect-ratio: 500 / 960;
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
        const source = await viewPixels(canvas.dataset['view'] as BodyMapView);
        if (run !== this.run) return;
        const style = getComputedStyle(canvas);
        const token = (name: string) =>
          rgb(context, style.getPropertyValue(`--gp-body-${name}`).trim());
        const colors: BodyMapColors = { primary: token('primary'), secondary: token('secondary') };
        const target = context.createImageData(WIDTH, HEIGHT);
        paintBodyMap(source.shade, source.ids, roles, colors, target.data);
        context.putImageData(target, 0, 0);
      }
    } catch {
      if (run === this.run) this.failed.set(true);
    }
  }
}
