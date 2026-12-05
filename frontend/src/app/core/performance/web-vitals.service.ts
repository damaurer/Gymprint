import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { DestroyRef, Injectable, inject } from '@angular/core';
import { NavigationEnd, NavigationStart, Router } from '@angular/router';

import { ClsWindow, deviceClass, report, routeTemplate } from './web-vitals';

export const VITALS_URL = '/api/public/vitals';

interface InteractionEntry extends PerformanceEntry {
  interactionId?: number;
}

interface LayoutShiftEntry extends PerformanceEntry {
  value: number;
  hadRecentInput: boolean;
}

/**
 * Web Vitals aus dem Betrieb (#126, ADR 0099): LCP beim ersten Aufruf, längste Interaktion (Näherung für INP) und
 * CLS je Seitenaufruf. Gemeldet wird beim Wechsel der Seite und beim Verlassen der App, nur mit Routen-Vorlage und
 * Geräteklasse; der Server verdichtet die Werte sofort zu Kennzahlen (Hinweis in den Datenschutzhinweisen, #129).
 * Ohne Unterstützung im Browser (z. B. Safari ohne Event Timing) fehlen die betroffenen Werte einfach.
 */
@Injectable({ providedIn: 'root' })
export class WebVitalsService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly destroyRef = inject(DestroyRef);
  private readonly cls = new ClsWindow();
  private lcp: number | undefined;
  private inp = 0;
  private route: string | undefined;
  private started = false;

  start(): void {
    const view = this.document.defaultView;
    if (this.started || !view || typeof PerformanceObserver === 'undefined') return;
    this.started = true;
    const supported = PerformanceObserver.supportedEntryTypes ?? [];
    const observers: PerformanceObserver[] = [];
    const observe = (
      type: string,
      callback: (entries: PerformanceEntryList) => void,
      extra = {},
    ) => {
      if (!supported.includes(type)) return;
      const observer = new PerformanceObserver((list) => callback(list.getEntries()));
      observer.observe({ type, buffered: true, ...extra });
      observers.push(observer);
    };
    // LCP nur beim ersten Aufruf der App; spätere Seiten wechseln ohne neues Laden
    observe('largest-contentful-paint', (entries) => {
      if (this.lcp !== -1) this.lcp = entries[entries.length - 1]?.startTime ?? this.lcp;
    });
    observe(
      'event',
      (entries) => {
        for (const entry of entries as InteractionEntry[]) {
          if (entry.interactionId) this.inp = Math.max(this.inp, entry.duration);
        }
      },
      { durationThreshold: 40 },
    );
    observe('layout-shift', (entries) => {
      for (const entry of entries as LayoutShiftEntry[]) {
        this.cls.add(entry.startTime, entry.value, entry.hadRecentInput);
      }
    });

    const events = this.router.events.subscribe((event) => {
      if (event instanceof NavigationStart && this.route) this.flush();
      if (event instanceof NavigationEnd)
        this.route = routeTemplate(this.router.routerState.snapshot.root);
    });
    const hidden = () => {
      if (this.document.visibilityState === 'hidden') this.flush();
    };
    this.document.addEventListener('visibilitychange', hidden);
    this.destroyRef.onDestroy(() => {
      events.unsubscribe();
      this.document.removeEventListener('visibilitychange', hidden);
      for (const observer of observers) observer.disconnect();
    });
  }

  /** Meldet den laufenden Seitenaufruf und beginnt einen neuen. */
  flush(): void {
    const view = this.document.defaultView;
    if (!this.route || !view || view.navigator.onLine === false) return;
    const body = report(this.route, deviceClass(view.innerWidth), {
      lcp: this.lcp !== undefined && this.lcp > 0 ? this.lcp : undefined,
      inp: this.inp,
      cls: this.cls.value,
    });
    // LCP gilt nur für den ersten Aufruf
    this.lcp = -1;
    this.inp = 0;
    this.cls.reset();
    if (!body) return;
    // keepalive: die Meldung kommt auch an, wenn die Seite gerade geschlossen wird
    this.http.post(VITALS_URL, body, { keepalive: true }).subscribe({ error: () => undefined });
  }
}
