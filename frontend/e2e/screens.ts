// Prüfliste je Screen-ID (#127, docs/qualitaet/barrierefreiheit.md): alle 88 IDs aus `design/screens.md`
// bzw. `klickdummy/assets/screens.js`, je ID wo axe sie prüft. Keine Importe, damit
// `tools/a11y-checklist.mjs` die Datei mit Node lesen kann.
//
// - `path`: Route, die `accessibility.e2e.ts` direkt aufruft (axe hell und dunkel, 320 px bei 200 %,
//   Fokus nicht verdeckt). `signedOut` ruft sie ohne Anmeldung auf.
// - `e2e`: Fachtest, in dem der Zustand entsteht und axe ihn prüft (nach dem Test oder mit
//   `expectAccessible` mitten im Test).
// - `exempt`: kein Bildschirm der App, mit Begründung.

export interface ScreenCheck {
  readonly id: string;
  readonly title: string;
  readonly path?: string;
  readonly signedOut?: boolean;
  readonly e2e?: readonly string[];
  readonly exempt?: string;
}

const NOTIFICATION =
  'Systembenachrichtigung des Betriebssystems, kein DOM der App; Text und Aktionen prüft devices.e2e.ts bzw. workout.e2e.ts, Screenreader im Protokoll';

export const SCREENS: readonly ScreenCheck[] = [
  // Einstieg
  { id: 'Willkommen', title: 'Willkommen und Anmeldung', path: '/welcome', signedOut: true },
  { id: 'Keycloak', title: 'Keycloak-Anmeldung', e2e: ['keycloak.e2e.ts'] },
  {
    id: 'Datenschutz',
    title: 'Datenschutzhinweise',
    path: '/settings/privacy',
    e2e: ['privacy.e2e.ts'],
  },
  { id: 'Erstgespraech', title: 'Erstgespräch mit dem Agenten', e2e: ['onboarding.e2e.ts'] },
  {
    id: 'ErstgespraechZusammenfassung',
    title: 'Erstgespräch: Zusammenfassung',
    e2e: ['onboarding.e2e.ts'],
  },
  {
    id: 'ErstgespraechFormular',
    title: 'Erstgespräch: Formular',
    path: '/onboarding/form',
    e2e: ['onboarding.e2e.ts'],
  },
  // Dashboard und Auswertung
  { id: 'Main', title: 'Dashboard', path: '/', e2e: ['home.e2e.ts'] },
  { id: 'DashboardLeer', title: 'Dashboard: leer', e2e: ['home.e2e.ts'] },
  { id: 'GymAuswahl', title: 'Dashboard: Gym-Auswahl', e2e: ['gym-detection.e2e.ts'] },
  { id: 'Statistik', title: 'Statistik', path: '/statistics', e2e: ['statistics.e2e.ts'] },
  { id: 'Historie', title: 'Trainingshistorie', path: '/history', e2e: ['history.e2e.ts'] },
  { id: 'HistorieDetail', title: 'Historie: Detail', e2e: ['history.e2e.ts'] },
  // Training
  {
    id: 'TrainingHinweis',
    title: 'Training: Hinweis vor dem Start',
    e2e: ['gym-detection.e2e.ts'],
  },
  { id: 'Training', title: 'Aktives Training', e2e: ['workout.e2e.ts'] },
  {
    id: 'TrainingRueckfrage',
    title: 'Training: Rückfrage per Sprache',
    e2e: ['voice-model.e2e.ts'],
  },
  { id: 'TrainingEinseitig', title: 'Training: einseitig', e2e: ['workout.e2e.ts'] },
  { id: 'TrainingHalten', title: 'Training: Halten auf Zeit', e2e: ['workout.e2e.ts'] },
  { id: 'TrainingIntervall', title: 'Training: Intervall', e2e: ['workout.e2e.ts'] },
  { id: 'TrainingAusdauer', title: 'Training: Ausdauer', e2e: ['workout.e2e.ts'] },
  { id: 'TrainingUeberspringen', title: 'Training: Übung überspringen', e2e: ['workout.e2e.ts'] },
  { id: 'Pause', title: 'Training: Pause', e2e: ['workout.e2e.ts'] },
  { id: 'PauseBenachrichtigung', title: 'Pausen-Benachrichtigung', exempt: NOTIFICATION },
  { id: 'TrainingBeenden', title: 'Training beenden', e2e: ['workout.e2e.ts'] },
  { id: 'Ergebnis', title: 'Ergebnis nach dem Training', e2e: ['workout.e2e.ts'] },
  // Pläne und Übungen
  { id: 'Plaene', title: 'Planübersicht', path: '/plans', e2e: ['plans.e2e.ts'] },
  { id: 'PlanMenue', title: 'Pläne: Menü', e2e: ['plan-file.e2e.ts'] },
  { id: 'Programm', title: 'Mein Programm', path: '/program', e2e: ['program.e2e.ts'] },
  { id: 'Planvorschlag', title: 'Planvorschlag prüfen', e2e: ['program-proposal.e2e.ts'] },
  { id: 'PlanAblehnen', title: 'Planvorschlag ablehnen', e2e: ['program-proposal.e2e.ts'] },
  { id: 'PlanBearbeiten', title: 'Plan bearbeiten', path: '/plans/new', e2e: ['plans.e2e.ts'] },
  { id: 'UebungAuswahl', title: 'Plan: Übung auswählen', e2e: ['plans.e2e.ts'] },
  { id: 'Konfigurator', title: 'Übungs-Konfigurator', e2e: ['plans.e2e.ts'] },
  { id: 'Erfassungsart', title: 'Konfigurator: Erfassungsart', e2e: ['plans.e2e.ts'] },
  { id: 'Bibliothek', title: 'Übungsbibliothek', path: '/exercises', e2e: ['exercises.e2e.ts'] },
  { id: 'BibliothekLeer', title: 'Bibliothek: kein Treffer', e2e: ['exercises.e2e.ts'] },
  { id: 'UebungDetail', title: 'Bibliothek: Übung', e2e: ['exercises.e2e.ts'] },
  {
    id: 'UebungNeu',
    title: 'Bibliothek: neue Übung',
    path: '/exercises/new',
    e2e: ['exercises.e2e.ts'],
  },
  { id: 'GeteilterPlan', title: 'Geteilter Plan', e2e: ['share.e2e.ts'] },
  // KI-Trainer
  { id: 'KiTrainer', title: 'KI-Trainer', path: '/coach', e2e: ['coach.e2e.ts'] },
  { id: 'KiTrainerLeer', title: 'KI-Trainer: leer', e2e: ['coach.e2e.ts'] },
  { id: 'KiTrainerOffline', title: 'KI-Trainer: offline', e2e: ['coach.e2e.ts'] },
  // Ernährung
  { id: 'Ernaehrung', title: 'Ernährung', path: '/nutrition', e2e: ['nutrition.e2e.ts'] },
  { id: 'ErnaehrungEintrag', title: 'Ernährung: Eintrag', e2e: ['nutrition.e2e.ts'] },
  // Einstellungen und Profil
  { id: 'Einstellungen', title: 'Einstellungen', path: '/settings', e2e: ['settings.e2e.ts'] },
  {
    id: 'EinstellungenKontrahenten',
    title: 'Einstellungen: Kontrahenten',
    path: '/settings/rivals',
    e2e: ['rivals.e2e.ts'],
  },
  { id: 'EinwilligungWiderrufen', title: 'Einwilligung widerrufen', e2e: ['rivals.e2e.ts'] },
  { id: 'Profil', title: 'Fitnessprofil', path: '/profile', e2e: ['profile.e2e.ts'] },
  { id: 'ProfilBearbeiten', title: 'Fitnessprofil bearbeiten', e2e: ['profile.e2e.ts'] },
  // Gyms und Geräte
  { id: 'GymSuche', title: 'Gym-Suche', path: '/gyms', e2e: ['gyms.e2e.ts'] },
  { id: 'Gym', title: 'Gym-Seite', e2e: ['gyms.e2e.ts'] },
  { id: 'HomegymTeilen', title: 'Homegym teilen', e2e: ['gyms.e2e.ts'] },
  { id: 'GymVerlauf', title: 'Gym: Verlauf', e2e: ['gyms.e2e.ts'] },
  {
    id: 'GymNameOrt',
    title: 'Gym einrichten 1: Name und Ort',
    path: '/gyms/new',
    e2e: ['gyms.e2e.ts'],
  },
  { id: 'GymHersteller', title: 'Gym einrichten 2: Hersteller', e2e: ['gyms.e2e.ts'] },
  { id: 'GymAbhakliste', title: 'Gym einrichten 3: Abhakliste', e2e: ['gyms.e2e.ts'] },
  { id: 'GymEinrichten', title: 'Gym einrichten: Gerät hinzufügen', e2e: ['gyms.e2e.ts'] },
  { id: 'GeraetNeu', title: 'Gerät erfassen: Übungen zuordnen', e2e: ['gyms.e2e.ts'] },
  { id: 'GeraetBearbeiten', title: 'Gerät bearbeiten', e2e: ['gyms.e2e.ts'] },
  // Kontrahenten
  { id: 'Kontrahenten', title: 'Kontrahenten: Übersicht', e2e: ['rivals-overview.e2e.ts'] },
  { id: 'KontrahentenPausiert', title: 'Kontrahenten: pausiert', e2e: ['rivals.e2e.ts'] },
  { id: 'KontrahentenLeer', title: 'Kontrahenten: leer', e2e: ['rivals.e2e.ts'] },
  { id: 'KontrahentenAlle', title: 'Kontrahenten: Alle', e2e: ['rivals-overview.e2e.ts'] },
  { id: 'KontrahentDetail', title: 'Kontrahent: Detail', e2e: ['rivals-overview.e2e.ts'] },
  {
    id: 'KontrahentBeenden',
    title: 'Kontrahent: Verbindung beenden',
    e2e: ['rivals-privacy.e2e.ts'],
  },
  { id: 'KontrahentBlockieren', title: 'Kontrahent: blockieren', e2e: ['rivals-overview.e2e.ts'] },
  { id: 'KontrahentMelden', title: 'Kontrahent: melden', e2e: ['rivals-overview.e2e.ts'] },
  { id: 'Reaktion', title: 'Reaktion wählen', e2e: ['rivals-reactions.e2e.ts'] },
  { id: 'Benachrichtigung', title: 'Benachrichtigungen Kontrahenten', exempt: NOTIFICATION },
  {
    id: 'KontrahentenEinwilligung',
    title: 'Einwilligung 1/3: Was geteilt wird',
    e2e: ['rivals.e2e.ts'],
  },
  {
    id: 'KontrahentenEinwilligung2',
    title: 'Einwilligung 2/3: So sehen dich andere',
    e2e: ['rivals.e2e.ts'],
  },
  {
    id: 'KontrahentenEinwilligung3',
    title: 'Einwilligung 3/3: Reaktionen an dich',
    e2e: ['rivals.e2e.ts'],
  },
  { id: 'Verbinden', title: 'Hinzufügen: Code zeigen', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'VerbindenPausiert', title: 'Hinzufügen: Code pausiert', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'VerbindenBestaetigen', title: 'Verbinden: bestätigen', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'VerbindenWarten', title: 'Verbinden: warten', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'VerbindenErfolg', title: 'Hinzufügen: verbunden', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'VerbindenFehler', title: 'Verbinden: Fehler', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'ScannenStart', title: 'Verbinden: Code scannen', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'Scannen', title: 'Verbinden: Kamerabild', e2e: ['rivals-connect.e2e.ts'] },
  { id: 'Zahlencode', title: 'Verbinden: Zahlencode', e2e: ['rivals-connect.e2e.ts'] },
  // Administration
  {
    id: 'Admin',
    title: 'Administration: Prüfliste',
    e2e: ['admin.e2e.ts', 'admin-exercises.e2e.ts'],
  },
  { id: 'AdminModeration', title: 'Administration: Moderation', e2e: ['admin-moderation.e2e.ts'] },
  {
    id: 'AdminHerstellerquellen',
    title: 'Administration: Herstellerquellen',
    exempt:
      'Noch nicht gebaut; entsteht mit Ausbaustufe 2 (#131 ff.) und bekommt dort seinen E2E-Test',
  },
  { id: 'AdminKi', title: 'Administration: KI-Konfiguration', e2e: ['admin-ai.e2e.ts'] },
  {
    id: 'AdminReaktionen',
    title: 'Administration: Reaktionsvorlagen',
    e2e: ['admin-rivals.e2e.ts'],
  },
  // Gestaltung (Artboards ohne eigenen Bildschirm; die Musterseite zeigt die Bausteine)
  { id: 'Stil', title: 'Stil: Neon Flow', path: '/design' },
  { id: 'Logo', title: 'Logo und App-Icons', path: '/design' },
  { id: 'Tokens', title: 'Design-Tokens', path: '/design' },
];
