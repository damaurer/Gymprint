import {
  ApplicationConfig,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import {
  provideHttpClient,
  withFetch,
  withInterceptors,
  withXsrfConfiguration,
} from '@angular/common/http';
import { TitleStrategy, provideRouter, withComponentInputBinding } from '@angular/router';

import { routes } from './app.routes';
import { unauthorizedInterceptor } from './core/auth/unauthorized.interceptor';
import { requestIdInterceptor } from './core/http/request-id.interceptor';
import { provideExerciseLibrary } from './core/exercises/provide-exercise-library';
import { provideI18n } from './core/i18n/i18n.config';
import { provideLocalStore } from './core/offline/provide-local-store';
import { PushService } from './core/notifications/push.service';
import { provideRouteWarmup } from './core/performance/route-warmup';
import { WebVitalsService } from './core/performance/web-vitals.service';
import { provideSync } from './core/offline/provide-sync';
import { provideFonts } from './core/performance/fonts';
import { networkActivityInterceptor } from './core/performance/network-activity';
import { consentInterceptor } from './core/privacy/consent.interceptor';
import { PreferencesService } from './core/preferences/preferences.service';
import { InstallService } from './core/pwa/install.service';
import { PwaUpdateService } from './core/pwa/pwa-update.service';
import { provideSettings } from './core/settings/provide-settings';
import { TranslatedTitleStrategy } from './layout/title-strategy';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withComponentInputBinding()),
    // Spring Security legt das CSRF-Token im Cookie XSRF-TOKEN ab und erwartet es im Header X-XSRF-TOKEN.
    provideHttpClient(
      withFetch(),
      withXsrfConfiguration({ cookieName: 'XSRF-TOKEN', headerName: 'X-XSRF-TOKEN' }),
      // 401 = Sitzung abgelaufen: Hinweis zeigen, lokale Daten behalten (#42);
      // 403 consent-required = neue Datenschutzhinweise: zur Abfrage (#45);
      // Korrelations-ID je Anfrage an den Server (TNFA-06, #124)
      // Offene Anfragen für den Abschluss der ersten Seite (#278)
      withInterceptors([
        requestIdInterceptor,
        unauthorizedInterceptor,
        consentInterceptor,
        networkActivityInterceptor,
      ]),
    ),
    provideI18n(),
    // Schriften nach der ersten Seite, mit Service Worker sofort (#278)
    provideFonts(),
    // Sprache, Einheit und Design vor dem ersten Bild setzen (gespeicherte Wahl, sonst Browser)
    provideAppInitializer(() => {
      inject(PreferencesService);
    }),
    // Service Worker im Hintergrund registrieren; das Installationsangebot früh abfangen (#38)
    provideAppInitializer(() => {
      inject(InstallService);
      void inject(PwaUpdateService).start();
    }),
    // Lokale Datenbank der angemeldeten Person öffnen, Migrationen vor dem ersten Zugriff (#49)
    provideLocalStore(),
    // Abgleich mit dem Server: Erstbefüllung, Warteschlange, Änderungen (#50)
    provideSync(),
    // Einstellungen aus dem Konto gelten auf allen Geräten (#51)
    provideSettings(),
    // Übungsbibliothek offline: nur bei neuer Version den Gesamtabzug laden (#55)
    provideExerciseLibrary(),
    // Web Push: Abonnement dieses Geräts beim Öffnen erneuern, im Hintergrund (#91)
    provideAppInitializer(() => {
      void inject(PushService).refresh();
    }),
    // Web Vitals aus dem Betrieb, ohne Personenbezug (#126)
    provideAppInitializer(() => {
      inject(WebVitalsService).start();
    }),
    // Bereichstexte der aufgerufenen Seite parallel zu Sitzung und Einwilligung laden (#258)
    provideRouteWarmup(routes),
    { provide: TitleStrategy, useClass: TranslatedTitleStrategy },
  ],
};
