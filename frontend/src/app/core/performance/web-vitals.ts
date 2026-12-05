import { ActivatedRouteSnapshot } from '@angular/router';

/** Ein Seitenaufruf, wie ihn der Server annimmt (#126, ADR 0099); nie die tatsächliche Adresse. */
export interface VitalsReport {
  route: string;
  device: 'phone' | 'tablet' | 'desktop';
  lcp?: number;
  inp?: number;
  cls?: number;
}

/** Routen-Vorlage aus der Konfiguration, z. B. `/gyms/:id` statt `/gyms/3f2…`. */
export function routeTemplate(root: ActivatedRouteSnapshot): string {
  const parts: string[] = [];
  let node: ActivatedRouteSnapshot | null = root;
  while (node) {
    const path = node.routeConfig?.path;
    if (path) parts.push(path);
    node = node.firstChild;
  }
  return '/' + parts.join('/');
}

/** Geräteklasse nach den Breiten aus docs/04 (unter 600 px Smartphone, unter 1200 px Tablet). */
export function deviceClass(width: number): VitalsReport['device'] {
  if (width < 600) return 'phone';
  if (width < 1200) return 'tablet';
  return 'desktop';
}

/**
 * Cumulative Layout Shift nach web.dev: größte Summe eines Fensters aus Verschiebungen, die höchstens 1 s auseinander
 * liegen und zusammen höchstens 5 s dauern; Verschiebungen kurz nach einer Eingabe zählen nicht.
 */
export class ClsWindow {
  private current = 0;
  private first = 0;
  private last = 0;
  private max = 0;

  add(startTime: number, value: number, hadRecentInput: boolean): void {
    if (hadRecentInput) return;
    if (this.current > 0 && startTime - this.last < 1000 && startTime - this.first < 5000) {
      this.current += value;
    } else {
      this.current = value;
      this.first = startTime;
    }
    this.last = startTime;
    this.max = Math.max(this.max, this.current);
  }

  get value(): number {
    return this.max;
  }

  reset(): void {
    this.current = this.first = this.last = this.max = 0;
  }
}

/** Gerundet und ohne leere Werte; `undefined`, wenn es nichts zu melden gibt. */
export function report(
  route: string,
  device: VitalsReport['device'],
  values: { lcp?: number; inp?: number; cls?: number },
): VitalsReport | undefined {
  const result: VitalsReport = { route, device };
  if (values.lcp !== undefined && values.lcp > 0) result.lcp = Math.round(values.lcp);
  if (values.inp !== undefined && values.inp > 0) result.inp = Math.round(values.inp);
  if (values.cls !== undefined) result.cls = Math.round(values.cls * 1000) / 1000;
  return result.lcp === undefined && result.inp === undefined && result.cls === undefined
    ? undefined
    : result;
}
