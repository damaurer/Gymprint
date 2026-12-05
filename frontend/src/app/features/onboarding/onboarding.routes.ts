import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3): Erstgespräch (#112, Screens `Erstgespraech` und
 * `ErstgespraechZusammenfassung`) und das Formular als Alternative (`ErstgespraechFormular`). Texte im Bereich
 * `onboarding`, Werte aus `profile`, Gym-Auswahl aus `gyms`.
 */
const AREAS = [
  withAreaTranslations('onboarding'),
  withAreaTranslations('profile'),
  withAreaTranslations('gyms'),
];

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    canMatch: AREAS,
    loadComponent: () => import('./onboarding').then((m) => m.OnboardingPage),
    data: { title: 'area.onboarding', icon: 'ai' } satisfies PageData,
  },
  {
    path: 'form',
    canMatch: AREAS,
    loadComponent: () => import('./onboarding-form').then((m) => m.OnboardingForm),
    data: { title: 'area.onboardingForm', icon: 'ai', back: '/onboarding' } satisfies PageData,
  },
];
