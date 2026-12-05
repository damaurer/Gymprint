import {
  EnvironmentProviders,
  Injector,
  inject,
  provideAppInitializer,
  runInInjectionContext,
} from '@angular/core';
import { Route, Routes } from '@angular/router';

import { signedInGuard } from '../auth/auth.guard';
import { hasSessionHint } from '../auth/session-hint';
import { areaOf, registerArea } from '../i18n/area-translations';

export interface WarmUpOptions {
  /** Merker einer Anmeldung auf diesem Gerät; ohne ihn bleibt alles hinter `signedInGuard` ungeladen. */
  readonly signedIn?: () => boolean;
  /** Bereich aus `withAreaTranslations` auf dem Weg der Route; ohne Rückruf werden keine Texte geladen. */
  readonly onArea?: (area: string) => void;
}

/**
 * Lädt beim Start die Bausteine der aufgerufenen Route schon vor den Guards (#258, ADR 0099). Der Router lädt
 * `loadComponent`/`loadChildren` erst, wenn Sitzung, Einwilligung und Grundtexte geprüft sind, und Kindrouten erst
 * nach ihrem Rahmen; beim ersten Besuch über ein langsames Netz kostete das mehrere Wellen. Hier laufen dieselben
 * Ladefunktionen sofort und parallel; der Router bekommt danach nur noch die fertigen Module. Entschieden wird
 * weiter in den Guards: Ohne Merker einer Anmeldung (`hasSessionHint`) lädt die Vorwärmung nichts hinter
 * `signedInGuard`, damit Gäste nicht den Rahmen laden. Fehler bleiben folgenlos, der Router lädt dann selbst.
 */
export function warmUpRoute(
  routes: Routes,
  path: string,
  options: WarmUpOptions = {},
): Promise<void> {
  const segments = path.split(/[?#]/)[0].split('/').filter(Boolean).map(decodeSegment);
  const signedIn = options.signedIn ?? hasSessionHint;
  return warm(routes, segments, signedIn, options.onArea).catch(() => undefined);
}

/**
 * Lädt im Start der App die Bereichstexte der aufgerufenen Route (`withAreaTranslations`) parallel zu Sitzung und
 * Einwilligung (#258); die Bausteine selbst lädt `main.ts` noch vor dem Start.
 */
export function provideRouteWarmup(routes: Routes): EnvironmentProviders {
  return provideAppInitializer(() => {
    const injector = inject(Injector);
    void warmUpRoute(routes, globalThis.location?.pathname ?? '/', {
      onArea: (area) =>
        void runInInjectionContext(injector, () => registerArea(area)).catch(() => undefined),
    });
  });
}

async function warm(
  routes: Routes,
  segments: string[],
  signedIn: () => boolean,
  onArea: ((area: string) => void) | undefined,
): Promise<void> {
  for (const route of routes) {
    const rest = match(route, segments);
    if (!rest) continue;
    if (route.canMatch?.includes(signedInGuard) && !signedIn()) return;
    for (const guard of route.canMatch ?? []) {
      const area = areaOf(guard);
      if (area) onArea?.(area);
    }
    const component = route.loadComponent?.();
    if (component) void Promise.resolve(component).catch(() => undefined);
    const children = route.children ?? (await loadChildren(route));
    if (children) await warm(children, rest, signedIn, onArea);
    return;
  }
}

/** Übrige Segmente, wenn die Route passt (vereinfacht wie der Router: `:param`, leerer Pfad, `pathMatch`). */
function match(route: Route, segments: string[]): string[] | null {
  if (route.redirectTo !== undefined || route.path === '**' || route.matcher) return null;
  const parts = route.path ? route.path.split('/') : [];
  if (parts.length > segments.length) return null;
  if (!parts.every((part, index) => part.startsWith(':') || part === segments[index])) return null;
  const rest = segments.slice(parts.length);
  const nested = !!route.children || !!route.loadChildren;
  if (rest.length && (route.pathMatch === 'full' || !nested)) return null;
  return rest;
}

async function loadChildren(route: Route): Promise<Routes | undefined> {
  if (!route.loadChildren) return undefined;
  const loaded: unknown = await route.loadChildren();
  return Array.isArray(loaded) ? (loaded as Routes) : undefined;
}

function decodeSegment(segment: string): string {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}
