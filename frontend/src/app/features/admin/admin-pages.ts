/**
 * Seiten der Administration (#44). Ein Eintrag erscheint erst, wenn der Server seinen Bereich meldet
 * (`AdminArea`-Bean je Modul, Feature-Schalter); spätere Aufgaben ergänzen hier Pfad und Route.
 * Reihenfolge wie im Artboard `Admin`: Prüfaufgaben zuerst, Betrieb und Benutzer am Ende.
 */
export interface AdminPage {
  /** Pfad unter /admin. */
  readonly path: string;
  /** Übersetzungsschlüssel des Namens. */
  readonly label: string;
  /** Bereich auf dem Server (`AdminArea.key`); bestimmt Sichtbarkeit und Zähler. */
  readonly area: string;
}

export const ADMIN_PAGES: readonly AdminPage[] = [
  { path: 'review', label: 'admin.nav.review', area: 'review' },
  { path: 'moderation', label: 'admin.nav.moderation', area: 'moderation' },
  { path: 'exercises', label: 'admin.nav.exercises', area: 'exercises' },
  { path: 'catalog', label: 'admin.nav.catalog', area: 'catalog' },
  { path: 'device-catalog', label: 'admin.nav.deviceCatalog', area: 'catalog' },
  {
    path: 'manufacturer-sources',
    label: 'admin.nav.manufacturerSources',
    area: 'manufacturer-sources',
  },
  { path: 'ai', label: 'admin.nav.ai', area: 'ai' },
  { path: 'reactions', label: 'admin.nav.reactions', area: 'reactions' },
  { path: 'rival-reports', label: 'admin.nav.rivalReports', area: 'rivalReports' },
  { path: 'plan-update', label: 'admin.nav.planUpdate', area: 'program' },
  { path: 'kpis', label: 'admin.nav.kpis', area: 'kpis' },
  { path: 'privacy', label: 'admin.nav.privacy', area: 'privacy' },
  { path: 'health', label: 'admin.nav.health', area: 'operations' },
  { path: 'metrics', label: 'admin.nav.metrics', area: 'operations' },
  { path: 'config', label: 'admin.nav.config', area: 'operations' },
  { path: 'loggers', label: 'admin.nav.loggers', area: 'operations' },
  { path: 'invitations', label: 'admin.nav.invitations', area: 'invitations' },
  { path: 'users', label: 'admin.nav.users', area: 'users' },
];
