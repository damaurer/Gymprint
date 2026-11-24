import {
  ApplicationConfig,
  inject,
  provideAppInitializer,
  provideBrowserGlobalErrorListeners,
} from '@angular/core';
import { provideHttpClient, withFetch, withXsrfConfiguration } from '@angular/common/http';
import { TitleStrategy, provideRouter, withComponentInputBinding } from '@angular/router';

import { routes } from './app.routes';
import { provideI18n } from './core/i18n/i18n.config';
import { PreferencesService } from './core/preferences/preferences.service';
import { TranslatedTitleStrategy } from './layout/title-strategy';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideRouter(routes, withComponentInputBinding()),
    // Spring Security legt das CSRF-Token im Cookie XSRF-TOKEN ab und erwartet es im Header X-XSRF-TOKEN.
    provideHttpClient(
      withFetch(),
      withXsrfConfiguration({ cookieName: 'XSRF-TOKEN', headerName: 'X-XSRF-TOKEN' }),
    ),
    provideI18n(),
    // Sprache, Einheit und Design vor dem ersten Bild setzen (gespeicherte Wahl, sonst Browser)
    provideAppInitializer(() => {
      inject(PreferencesService);
    }),
    { provide: TitleStrategy, useClass: TranslatedTitleStrategy },
  ],
};
