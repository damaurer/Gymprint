import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';
import { Settings } from './settings';

export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    canMatch: [withAreaTranslations('settings')],
    component: Settings,
    data: { title: 'nav.settings' } satisfies PageData,
  },
  {
    // Volltext der Datenschutzhinweise, auch offline (FA-SET-11, #45)
    path: 'privacy',
    canMatch: [withAreaTranslations('privacy')],
    loadComponent: () => import('../privacy/privacy-page').then((m) => m.PrivacyPage),
    data: { title: 'area.privacyNotice', back: '/settings' } satisfies PageData,
  },
  {
    // Festes Gym bzw. Anbieter und Favoriten (#82), auch offline
    path: 'gym',
    canMatch: [withAreaTranslations('settings'), withAreaTranslations('gyms')],
    loadComponent: () => import('./my-gym').then((m) => m.MyGym),
    data: { title: 'settings.gym.mine', back: '/settings' } satisfies PageData,
  },
  {
    // Geräte mit Benachrichtigungen und Offline-Daten dieses Geräts (#91, FA-SET-09)
    path: 'devices',
    canMatch: [withAreaTranslations('settings')],
    loadComponent: () => import('./devices').then((m) => m.Devices),
    data: { title: 'settings.devices.title', back: '/settings' } satisfies PageData,
  },
  {
    // KI-Verbrauch der Person (#254, FA-AI-19): Kosten im Monat, sechs Monate, Aufteilung nach Art; offline letzter Stand
    path: 'ai-usage',
    canMatch: [withAreaTranslations('settings')],
    loadComponent: () => import('./ai-usage').then((m) => m.AiUsageSettings),
    data: { title: 'settings.usage.title', back: '/settings' } satisfies PageData,
  },
  {
    // Kontrahenten-Modus (#115, FA-SET-13): Schalter, Werte, Details, Ruhezeiten, Widerruf; auch offline
    path: 'rivals',
    canMatch: [withAreaTranslations('settings')],
    loadComponent: () => import('./rivals').then((m) => m.RivalSettings),
    data: { title: 'settings.rivals.title', back: '/settings' } satisfies PageData,
  },
  {
    // Quellen und Lizenzen der Übungen, Schriften und Symbole (#55), auch offline
    path: 'about',
    canMatch: [withAreaTranslations('settings'), withAreaTranslations('exercises')],
    loadComponent: () => import('./about').then((m) => m.About),
    data: { title: 'settings.about.title', back: '/settings' } satisfies PageData,
  },
];
