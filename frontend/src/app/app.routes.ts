import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: '',
    loadComponent: () => import('./features/home/home').then((m) => m.Home),
  },
  {
    // Musterseite des Designsystems (#32), ohne Anmeldung und ohne Daten
    path: 'design',
    loadComponent: () => import('./features/design/design-system').then((m) => m.DesignSystem),
  },
  { path: '**', redirectTo: '' },
];
