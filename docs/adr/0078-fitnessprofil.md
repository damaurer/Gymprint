# ADR 0078: Fitnessprofil und Einwilligung in Gesundheitsangaben

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #105, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-PROF · Art. 9 DSGVO · docs/03 B8 · TNFA-05 · Klärung #23 (Empfehlungen umgesetzt)
- Bezug: ADR 0018 (Eigentümerprinzip) · ADR 0023/0025 (Synchronisation) · ADR 0027 (Datenauskunft, Kontolöschung) · ADR 0051 (Diagramme) · ADR 0070 (Anonymisierung) · ADR 0072/0073 (Werkzeuge, Planerzeugung)

## Kontext

Der KI-Trainer braucht Ziel, Erfahrung, Verfügbarkeit, Leistungswerte, Einschränkungen, Vorlieben und Notizen der Person, um Pläne vorzuschlagen. Ein Teil davon sind Gesundheitsangaben (Körperdaten, Einschränkungen), die nur mit ausdrücklicher Einwilligung verarbeitet werden dürfen. Das Profil muss offline bearbeitbar sein und auf allen Geräten gleich aussehen. Später füllt das Erstgespräch (#112) dieselben Abschnitte und zeigt, was aus dem Gespräch stammt.

## Entscheidung

### Modul `profile`

Entitäten, alle `OwnedEntity` mit `OwnedRepository`, synchronisiert über je einen `EntitySyncHandler` (`FIELD_LATEST_WINS`, Feldzeitstempel):

| Entität (Sync-Name) | Inhalt | ID |
|---|---|---|
| `FitnessProfile` (`fitness-profile`) | Haupt- und Nebenziel, Erfahrung, Trainingsjahre, Tage pro Woche, bevorzugte Wochentage (Bitmaske Montag = 1), Minuten je Einheit, Geburtsjahr, Größe, Geschlecht, bekannte Maxima der vier Grundübungen | Profil-ID |
| `BodyMeasurement` (`body-measurement`) | Gewicht (kg, eine Nachkommastelle) und Körperfett je Tag | aus Person und Datum (`ProfileIds.bodyMeasurement`, im Client `bodyMeasurementId`) |
| `Limitation` (`limitation`) | betroffene Bereiche, zu vermeidende Bewegungen, Beschreibung, aktiv seit | Profil-ID |
| `ExercisePreference` (`exercise-preference`) | Übung und Art (`favorite`, `disliked`, `excluded`) | aus Person und Übung |
| `TrainingNote` (`training-note`) | Text, Herkunft, aktiv | frei |
| `HealthDataConsent` (`health-data-consent`) | Fassung, erteilt, widerrufen | frei, Server |
| `SettingProvenance` (`setting-provenance`, `SERVER_ONLY`) | Herkunft je Abschnitt mit Zeitpunkt und Zitat | frei, Server |

Normierte Werte sind Enums mit `WireValue`. Bereiche und Bewegungen sind feste Listen (`BodyArea`, `AvoidedMovement`), damit der Trainer sie ohne Freitext versteht und `AiRun.health` sie vergröbern kann; der Freitext bleibt die Beschreibung.

**Abweichung vom Issue:** Einschränkungen sind ein Eintrag je Person statt einer Liste. Mehrere Einträge brächten Zusammenführungsfragen (zwei Geräte legen „Knie“ an) ohne Nutzen für den Trainer; Bereiche sind ohnehin eine Mehrfachauswahl. „Aktiv seit“ setzt der Server, wenn aus „keine“ eine Einschränkung wird.

### Gesundheitsangaben nur im Modul und nur mit Einwilligung

- Geburtsjahr, Größe, Körperdaten und Einschränkungen sind Gesundheitsangaben (`ProfileSection.health()`). Schreiben mit einem Wert verlangt eine gültige Einwilligung (403 `health-consent-required`), Leeren geht immer.
- **Erteilen nur online** über `POST /api/profile/health-consent` mit der Fassung (`HealthDataConsent.CURRENT_VERSION`, im Client `HEALTH_CONSENT_VERSION`); eine andere Fassung ergibt 409 `health-consent-outdated`. Über die Warteschlange lässt sich keine Einwilligung anlegen, weil sie den Zeitpunkt der Erklärung belegen muss.
- **Widerrufen auch offline** als Änderung `{revoked: true, purge?}` an der Einwilligung. Er wirkt im Gerät sofort (gesperrte Abschnitte) und auf dem Server ab dem nächsten Vorschlag: `HealthConsentService.revoke` schwärzt Zitate zu Gesundheitsabschnitten und meldet `HealthDataConsentRevoked`. Mit `purge` („Gesundheitsangaben auch löschen“) löscht er Messungen, Einschränkungen, deren Herkunft sowie Geburtsjahr und Größe.
- **Momentaufnahmen schwärzen (docs/03 B8):** `CoachHealthRedaction` hört auf das Ereignis und entfernt in gespeicherten Ergebnissen von `get_fitness_profile` den Teil `health` (`healthRedacted: true`) und die Debug-Spur der betroffenen Läufe. Künftige Momentaufnahmen (Programmvorschläge, #107) hängen sich an dasselbe Ereignis.
- **Isolation:** Gesundheitsangaben liest außerhalb des Moduls nur `ProfileService` (Fassade, `coachProfile` liefert `health` nur mit Einwilligung). ArchUnit prüft das (`HEALTH_DATA_STAYS_IN_PROFILE`), außerdem `NO_ADMIN_READS_PROFILE`: Es gibt keine Admin-API auf das Profil; Kennzahlen zählen höchstens ohne Inhalt.
- Das Geschlecht verlässt das Modul nie, auch nicht zum Trainer. Es dient nur `ProfileService.textVariant` (`NEUTRAL`, `FEMALE`, `MALE`; divers und keine Angabe = neutral) für die Anrede in Texten.

### Herkunft „aus dem Gespräch“

`ProfileService.recordProvenance` hält je Abschnitt Herkunft, Zeitpunkt und Zitat (höchstens 500 Zeichen) fest; Zitate zu Gesundheitsabschnitten nur mit Einwilligung. Ändert die Person ein Feld des Abschnitts selbst (und gewinnt die Änderung), entfällt das Kennzeichen (`ProvenanceService.editedByPerson`). Das Erstgespräch (#112) ruft nur diese Methode.

### Werkzeug und Planerzeugung

- `get_fitness_profile` (`GetFitnessProfileTool`) liefert Ziel, Erfahrung, Verfügbarkeit, bekannte Maxima und geschätzte Maxima aus der Historie (Bestwert `estimated_max`), Vorlieben mit Übungsverweisen, aktive Notizen (über `run.text` maskiert) und nur mit Einwilligung `health` vergröbert: Altersgruppe, Größe, Gewicht gerundet mit relativem Datum, Körperfett gerundet, Einschränkungen über `run.health`, zu vermeidende Bewegungen. Ohne Einwilligung steht dort nur ein Hinweis. Fehlende Angaben stehen in `missing`, damit der Trainer gezielt fragt.
- Der Systemprompt (Fassung 5) nennt das Werkzeug vor der Planung. `generate_workout_plan` nimmt ausgeschlossene Übungen schon vor der Auswahl aus dem Bestand (`ProfileService.excludedExercises`).
- `ProfileSubjectSource` meldet der Anonymisierung, ob die Einwilligung besteht.

### Bildschirm `/profile`

Erreichbar über Einstellungen → „Fitnessprofil“. Karten je Abschnitt in der Reihenfolge Ziel, Erfahrung, Verfügbarkeit, (Zustimmung), Körperdaten, Leistungswerte, Einschränkungen, Vorlieben, Notizen; leere Abschnitte zeigen „keine Angabe“, Gesundheitsabschnitte ohne Zustimmung „gesperrt“. Bearbeiten je Abschnitt im Bottom Sheet (ab 900 px Dialog), Vorlieben und Notizen speichern sofort. Der Schalter „Gesundheitsangaben verwenden“ zeigt das Datum der Zustimmung, ist offline zum Zustimmen gesperrt, der Widerruf fragt „behalten“ oder „löschen“. Der Hinweis „keine Diagnosen“ steht bei der Zustimmung und im Sheet der Einschränkungen. „Gespräch erneut führen“ führt zu `/onboarding` (#112).

**Abweichung vom Artboard `ProfilDesktop`:** Statt „links Abschnitte, rechts Formular“ ab Tablet ein Raster aus Karten (zwei, ab 1200 px drei Spalten) mit demselben Sheet als Dialog. So gibt es ein Bearbeitungsmuster für alle Größen (ADR 0010) und keine zweite Formularansicht.

Gewicht und Körperfett zeigt `gp-body-chart` (Liniendiagramm aus `shared/charts`, lokal, auch offline) im Profil und als Karte der Statistik im gewählten Zeitraum, beides nur mit Zustimmung.

### Datenvertrag

`ProfileDataContributor` (Abschnitt `fitnessProfile`, Reihenfolge `UserDataOrder.FITNESS_PROFILE`) exportiert alles einschließlich Einwilligungsverlauf und Herkunft (Auskunft). Der Import ergänzt nur: Profil ohne vorhandenes, Gesundheitsangaben nur mit gültiger Einwilligung (sonst Konflikt), Vorlieben zu bekannten Übungen, Notizen mit neuen IDs; Einwilligungen und Herkunft nie. Zusammenführen und Löschen von Übungen hängt Vorlieben um bzw. entfernt sie (`ExercisePreferenceUsage`). Im Client baut `fitnessProfileExportSection` denselben Abschnitt ohne Verbindung.

## Folgen

- Das Erstgespräch (#112) und Programmvorschläge (#107) bauen auf `ProfileService` und `HealthDataConsentRevoked` auf.
- Eine neue Fassung der Einwilligungserklärung heißt: `CURRENT_VERSION` und `HEALTH_CONSENT_VERSION` erhöhen; bestehende Einwilligungen gelten dann nicht mehr und die Person stimmt neu zu.
- Neue Gesundheitsfelder müssen in `ProfileSection.health()`, in die Sperre der SyncHandler und in `purge`.
