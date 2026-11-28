# ADR 0085: Erstgespräch im Client und Formular als Alternative

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #112, Epic Fitnessprofil und Erstgespräch
- Anforderungen: FA-ONB-01, FA-ONB-02 (Text), FA-ONB-08 bis FA-ONB-11, FA-ONB-15, FA-ONB-16 · FA-FIT-11 · Abnahmekriterium 16 (Client, ohne Sprache)
- Bezug: ADR 0074 (Chat im Client) · ADR 0078 (Fitnessprofil) · ADR 0080 (Programmvorschläge) · ADR 0084 (Erstgespräch auf dem Server)

## Kontext

Der Server führt das Erstgespräch (ADR 0084). Der Client braucht einen zielgerichteten Chat mit Fortschritt, Antwortvorschlägen, Korrektur, Einwilligungskarte und Zusammenfassung, auf großen Bildschirmen die Spalte „Was ich bisher weiß“, und für alle, die nicht chatten wollen oder offline sind, ein Formular mit demselben Ergebnis.

## Entscheidung

### Store und Verlauf

- Nur über `OnboardingService` (`core/onboarding/onboarding.service.ts`), Regeln für die Oberfläche in `core/onboarding/onboarding.ts` (Feldtexte `fieldText`, erkannte Felder `recognized`, „Verstanden: …“ über `understoodFields`, „Reicht so“ über `isEnough`, Pflichtangaben im Profil über `profileComplete`).
- Das Gespräch geht nur online. Deshalb liest der Client den Verlauf aus dem Stand (`OnboardingDto.messages`, neu) statt aus dem Spiegel; eine entstehende Antwort verfolgt er wie der Chat über `readRunEvents` mit `Last-Event-ID` und lädt danach den Stand. Beim Öffnen setzt er ein offenes Gespräch fort (`GET …/current`, sonst `POST`), auch eine Antwort, die auf einem anderen Gerät noch entsteht.
- „Noch etwa 3 Fragen“ schätzt der Server (`OnboardingDto.remaining`, `OnboardingStore.remaining`: offene Pflichtfelder, nie gefragte optionale Felder, Widersprüche, offene Einwilligung, begrenzt auf die Fragen bis etwa zehn).
- „Verstanden: …“ entsteht im Client aus dem Vergleich der Stände vor und nach einem Lauf und bleibt in der Sitzung (`sessionStorage`); Antippen öffnet die Korrektur des ersten Felds.

### Chat und Erstgespräch getrennt

- Die Konversation eines Erstgesprächs ist im Spiegel mit `onboarding: true` gekennzeichnet (`ConversationSyncHandler`). `CoachService` zeigt sie nicht und verbindet sich nicht mit ihren Läufen; „Chat leeren“ (`ConversationService.clearAll`) lässt sie stehen, damit ein offenes Gespräch fortgesetzt werden kann.

### Oberfläche

- `/onboarding` (`OnboardingPage`): Kopfzeile „Dein erster Plan“ mit Fortschritt und Link „Formular“, Antwortvorschläge des Servers als große Chips plus immer „Reicht so, erstell den Plan“, Einwilligungskarte statt der Chips bei `pending.kind = consent` (Fassung `HEALTH_CONSENT_VERSION`), Zusammenfassung `gp-onboarding-summary` mit „Annahme“ und „Ändern“ je Zeile, Korrektur im Bottom Sheet `OnboardingFieldSheet` (geprüft vom Server). Nach der Bestätigung „Plan wird erstellt …“ und die Karte zum Vorschlag (`/program/proposal`). Ab 600 px rechts die Spalte „Was ich bisher weiß“, dort direkt änderbar. Offline oder bei ausgeschaltetem Trainer ist das Gespräch gesperrt und die Seite bietet das Formular an.
- Die Zustimmung zur Gym-Erkennung aus der Bestätigung schreibt der Client über `CurrentGymService.setConsent` in die Geräteeinstellung.
- Einstiege: nach der ersten Bestätigung der Datenschutzhinweise (`Consent`), „Gespräch erneut führen“ im Profil, „Neues Gespräch“ im Programm und „Programm erstellen lassen“, wenn Pflichtangaben im Profil fehlen (`ProgramProposalPanel.create`).

### Formular

- `/onboarding/form` (`OnboardingForm`): Ziel, Erfahrung, Tage und Dauer, Gym (festes Gym oder Anbieter, Suche, „In der Nähe“, „Gym anlegen“, „Homegym anlegen“), Gym-Erkennung; „Weiter“ und „Überspringen“. Es schreibt über die Warteschlange (`ProfileService.saveProfile(…, { origin: 'form' })`, `GymStore.setHomeGym`/`setProvider`, `CurrentGymService.setConsent`) und geht offline. Online fordert es den Vorschlag über `ProposalRequestFlow` an, offline sagt es, dass das unter Programm geht.
- **Herkunft „Formular“:** Ein Profil-Patch darf das Kennzeichen `origin: "form"` tragen; `ProfileEntitySyncHandler` entfernt es vor der Anwendung und setzt für die betroffenen Abschnitte die Herkunft `form`, statt sie aufzuheben. Jede spätere eigene Änderung hebt sie wie bisher auf.

## Abweichungen

- Der Screenshot-Vergleich der drei Screens entfällt: Die E2E-Tests vergleichen bisher keine Bildschirmfotos, und das würde je Browser eigene Referenzbilder verlangen. Die Screens prüfen Komponententests (Rollen, Namen, axe) und der E2E-Test mit axe in hell und dunkel.
- Die E2E-Tests spielen die Antworten von `/api/ai/onboarding` vor wie `coach.e2e.ts`; Gesprächsführung und Abnahmekriterium 16 mit `ReplayChatModel` prüft `OnboardingIT`. Fortsetzen auf einem zweiten Gerät prüft der E2E-Test mit einem zweiten Browserkontext gegen denselben vorgespielten Stand.
- Das Mikrofon ist bis #114 ein gesperrter Platzhalter.

## Folgen

- Das Erstgespräch hängt nicht am Spiegel; Offline-Lesen ist nicht nötig, weil das Gespräch ohnehin nur online geht.
- Das Formular schreibt dieselben Profilfelder wie die Bestätigung des Gesprächs; Vorlieben, Einschränkungen und Notizen pflegt die Person danach im Profil.

## Nachtrag: Prüfung (28.11.2026)

- Das Formular übernimmt Angaben aus dem Profil auch, wenn der Spiegel erst nach dem Öffnen gelesen ist (Neuladen, Link), statt Tage und Dauer mit den Vorgaben 3 und 60 zu überschreiben; vor der Anforderung des Vorschlags gleicht es die Warteschlange ab.
- Die Ergebniskarte nach der Bestätigung liest den ersten Vorschlag über `ProgramService.proposalById`: fehlgeschlagen oder schon entschieden zeigt sie nicht mehr „fertig“ bzw. „wird erstellt“.
- Korrektur der Einschränkungen behält den Freitext aus dem Gespräch (`note`), Client und Server.
- `consentInterceptor` wartet eine laufende Navigation ab, bevor er zur Abfrage führt. Nach der Anmeldung über einen geteilten Link bekam eine frühe Anfrage (`/api/push/vapid-public-key`) 403 `consent-required`, während `signedInGuard` das Ziel schon eingelöst hatte; die Abfrage lief dann ohne `returnUrl`, und nach der ersten Bestätigung landete die Person im Erstgespräch statt beim Link (E2E „Plan teilen … unabhängige Kopie“; die frühe Push-Anfrage kam mit #91/#92).
- Offline-Export eigener Übungen enthält `sourceLinks` wie der Server (#75).
