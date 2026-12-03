# Gymprint Screens (Design-Canvas "Neon Flow")

Stand 19.11.2026, Nachtrag 03.12.2026 (#129). Canvas: https://claude.ai/artifact/FtdyCHVABmFLxD3BCS6LTr (privat, Freigabe über das Share-Menü).

Jeder Screen hat eine ID (Dateiname ohne .dc.html). Fassungen: `<ID>` Smartphone dunkel 390×844, `<ID>Hell`, `<ID>Tablet` 1024×768, `<ID>TabletHell`, `<ID>Desktop` 1440×900, `<ID>DesktopHell`. Ausnahmen: Dashboard heißt Main (Tablet MainTablet, Desktop Desktop), Training-Tablet heißt TabletTraining. Admin-Seiten gibt es nur als Desktop 1280×800 dunkel und hell.

| ID | Titel |
|---|---|
| Willkommen | Willkommen und Anmeldung |
| Keycloak | Keycloak-Anmeldung |
| Datenschutz | Datenschutzhinweise |
| Erstgespraech | Erstgespräch mit dem Agenten |
| ErstgespraechZusammenfassung | Erstgespräch: Zusammenfassung |
| ErstgespraechFormular | Erstgespräch: Formular |
| Main | Dashboard |
| DashboardLeer | Dashboard: leer |
| GymAuswahl | Dashboard: Gym-Auswahl |
| Statistik | Statistik |
| Historie | Trainingshistorie |
| HistorieDetail | Historie: Detail |
| Training | Aktives Training |
| TrainingHinweis | Training: Hinweis vor dem Start |
| TrainingRueckfrage | Training: Rückfrage per Sprache |
| TrainingEinseitig | Training: einseitig |
| TrainingHalten | Training: Halten auf Zeit |
| TrainingIntervall | Training: Intervall |
| TrainingAusdauer | Training: Ausdauer |
| TrainingUeberspringen | Training: Übung überspringen |
| Pause | Training: Pause |
| PauseBenachrichtigung | Pausen-Benachrichtigung |
| TrainingBeenden | Training beenden |
| Ergebnis | Ergebnis nach dem Training |
| Plaene | Planübersicht |
| PlanMenue | Pläne: Menü |
| Programm | Mein Programm |
| Planvorschlag | Planvorschlag prüfen |
| PlanAblehnen | Planvorschlag ablehnen |
| PlanBearbeiten | Plan bearbeiten |
| UebungAuswahl | Plan: Übung auswählen |
| Konfigurator | Übungs-Konfigurator |
| Erfassungsart | Konfigurator: Erfassungsart |
| Bibliothek | Übungsbibliothek |
| BibliothekLeer | Bibliothek: kein Treffer |
| UebungDetail | Bibliothek: Übung |
| UebungNeu | Bibliothek: neue Übung |
| GeteilterPlan | Geteilter Plan |
| KiTrainer | KI-Trainer |
| KiTrainerLeer | KI-Trainer: leer |
| KiTrainerOffline | KI-Trainer: offline |
| Ernaehrung | Ernährung |
| ErnaehrungEintrag | Ernährung: Eintrag |
| Einstellungen | Einstellungen |
| EinstellungenKontrahenten | Einstellungen: Kontrahenten |
| EinwilligungWiderrufen | Einwilligung widerrufen |
| Profil | Fitnessprofil |
| ProfilBearbeiten | Fitnessprofil bearbeiten |
| GymSuche | Gym-Suche |
| Gym | Gym-Seite |
| HomegymTeilen | Homegym teilen |
| GymVerlauf | Gym: Verlauf |
| GymNameOrt | Gym einrichten 1: Name und Ort |
| GymHersteller | Gym einrichten 2: Hersteller |
| GymAbhakliste | Gym einrichten 3: Abhakliste |
| GymEinrichten | Gym einrichten: Gerät hinzufügen |
| GeraetNeu | Gerät erfassen: Übungen zuordnen |
| GeraetBearbeiten | Gerät bearbeiten |
| Kontrahenten | Kontrahenten: Übersicht |
| KontrahentenPausiert | Kontrahenten: pausiert |
| KontrahentenLeer | Kontrahenten: leer |
| KontrahentenAlle | Kontrahenten: Alle |
| KontrahentDetail | Kontrahent: Detail |
| KontrahentBeenden | Kontrahent: Verbindung beenden |
| KontrahentBlockieren | Kontrahent: blockieren |
| KontrahentMelden | Kontrahent: melden |
| Reaktion | Reaktion wählen |
| Benachrichtigung | Benachrichtigungen Kontrahenten |
| KontrahentenEinwilligung | Einwilligung 1/3: Was geteilt wird |
| KontrahentenEinwilligung2 | Einwilligung 2/3: So sehen dich andere |
| KontrahentenEinwilligung3 | Einwilligung 3/3: Reaktionen an dich |
| Verbinden | Hinzufügen: Code zeigen |
| VerbindenPausiert | Hinzufügen: Code pausiert |
| VerbindenBestaetigen | Verbinden: bestätigen |
| VerbindenWarten | Verbinden: warten |
| VerbindenErfolg | Hinzufügen: verbunden |
| VerbindenFehler | Verbinden: Fehler |
| ScannenStart | Verbinden: Code scannen |
| Scannen | Verbinden: Kamerabild |
| Zahlencode | Verbinden: Zahlencode |
| Admin | Administration: Prüfliste |
| AdminModeration | Administration: Moderation |
| AdminHerstellerquellen | Administration: Herstellerquellen |
| AdminKi | Administration: KI-Konfiguration |
| AdminReaktionen | Administration: Reaktionsvorlagen |
| Stil | Stil: Neon Flow |
| Logo | Logo und App-Icons |
| Tokens | Design-Tokens |

88 Einträge, 493 Artboards insgesamt.

## Bildschirme der App ohne eigenes Artboard (Nachtrag #129)

Diese Bildschirme sind in der Umsetzung entstanden und folgen den Mustern der Artboards (Bausteine aus `shared/ui`, Admin-Seiten mit `gp-admin-page`). Sie bekommen keine eigene Screen-ID; das Benutzerhandbuch (docs/07) beschreibt sie im genannten Abschnitt, die Barrierefreiheit prüft `frontend/e2e/accessibility.e2e.ts` über die Route.

| Route | Bildschirm | Vorbild | Handbuch |
|---|---|---|---|
| `/consent` | Zustimmung zu den Datenschutzhinweisen | Datenschutz | 2.3 |
| `/exercises/:id/edit` | Eigene Übung bearbeiten | UebungNeu | 6.1 |
| `/program/history` | Versionsverlauf des Programms | Programm | 5.5a |
| `/gyms/:id/edit` | Stammdaten eines Gyms bearbeiten | GymNameOrt | 9.2 |
| `/settings/devices` | Einstellungen: Geräte (Push, Ansagen, Sprachpaket) | Einstellungen | 10.1 |
| `/settings/about` | Einstellungen: Über Gymprint | Einstellungen | 10.1 |
| `/rivals/blocked` | Blockierte Personen | KontrahentenAlle | 11.16 |
| `/admin/rival-reports` | Administration: Meldungen im Kontrahenten-Modus | AdminReaktionen | 12.5 |
| `/admin/ai`, `/admin/plan-update` | Administration: KI-Konfiguration und Planaktualisierung | AdminKi | 12.6 |
| `/admin/exercises`, `/admin/catalog` | Administration: Übungen, Gerätearten | AdminModeration | 12.6, 12.3 |
| `/admin/kpis`, `/admin/health`, `/admin/metrics`, `/admin/config`, `/admin/loggers` | Administration: Kennzahlen und Betrieb | Admin | 12.6 |
| `/admin/privacy`, `/admin/invitations`, `/admin/users` | Administration: Datenschutzhinweise, Einladungen, Konten | Admin | 12.6 |
