import { EnvironmentProviders, Provider, inject, provideAppInitializer } from '@angular/core';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';

import { PreferencesService } from '../app/core/preferences/preferences.service';

import de from '../../public/i18n/de.json';
import en from '../../public/i18n/en.json';
import adminDe from '../../public/i18n/admin/de.json';
import adminEn from '../../public/i18n/admin/en.json';
import exercisesDe from '../../public/i18n/exercises/de.json';
import exercisesEn from '../../public/i18n/exercises/en.json';
import gymsDe from '../../public/i18n/gyms/de.json';
import gymsEn from '../../public/i18n/gyms/en.json';
import historyDe from '../../public/i18n/history/de.json';
import historyEn from '../../public/i18n/history/en.json';
import nutritionDe from '../../public/i18n/nutrition/de.json';
import nutritionEn from '../../public/i18n/nutrition/en.json';
import onboardingDe from '../../public/i18n/onboarding/de.json';
import onboardingEn from '../../public/i18n/onboarding/en.json';
import plansDe from '../../public/i18n/plans/de.json';
import plansEn from '../../public/i18n/plans/en.json';
import profileDe from '../../public/i18n/profile/de.json';
import profileEn from '../../public/i18n/profile/en.json';
import programDe from '../../public/i18n/program/de.json';
import programEn from '../../public/i18n/program/en.json';
import privacyDe from '../../public/i18n/privacy/de.json';
import privacyEn from '../../public/i18n/privacy/en.json';
import rivalsDe from '../../public/i18n/rivals/de.json';
import rivalsEn from '../../public/i18n/rivals/en.json';
import settingsDe from '../../public/i18n/settings/de.json';
import settingsEn from '../../public/i18n/settings/en.json';
import statisticsDe from '../../public/i18n/statistics/de.json';
import statisticsEn from '../../public/i18n/statistics/en.json';

/**
 * Echte Übersetzungen für Komponententests, ohne HTTP-Loader: Deutsch als Standard, Englisch für
 * Tests des Sprachwechsels. Bereichsdateien (public/i18n/<bereich>/) hier ergänzen.
 */
export function provideTestTranslations({ forceGerman = true }: { forceGerman?: boolean } = {}): (
  Provider | EnvironmentProviders
)[] {
  return [
    provideTranslateService({ lang: 'de', fallbackLang: 'de' }),
    provideAppInitializer(() => {
      const translate = inject(TranslateService);
      translate.setTranslation('de', {
        ...de,
        ...settingsDe,
        ...adminDe,
        ...privacyDe,
        ...exercisesDe,
        ...plansDe,
        ...historyDe,
        ...statisticsDe,
        ...gymsDe,
        ...nutritionDe,
        ...profileDe,
        ...programDe,
        ...onboardingDe,
        ...rivalsDe,
      });
      translate.setTranslation('en', {
        ...en,
        ...settingsEn,
        ...adminEn,
        ...privacyEn,
        ...exercisesEn,
        ...plansEn,
        ...historyEn,
        ...statisticsEn,
        ...gymsEn,
        ...nutritionEn,
        ...profileEn,
        ...programEn,
        ...onboardingEn,
        ...rivalsEn,
      });
      // jsdom meldet en-US; Tests laufen unabhängig davon auf Deutsch.
      if (forceGerman) inject(PreferencesService).language.set('de');
    }),
  ];
}
