# ADR 0084: Erstgespräch auf dem Server

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #111, Epic Fitnessprofil und Erstgespräch
- Anforderungen: FA-ONB-03 bis FA-ONB-09, FA-ONB-11 bis FA-ONB-14 · FR-24 · Abnahmekriterium 16 (Serverteil) · TNFA-05
- Bezug: ADR 0070 (Anonymisierung) · ADR 0071 (Agentenlauf) · ADR 0078 (Fitnessprofil) · ADR 0080 (Programmvorschläge) · ADR 0081 (Entscheidung) · ADR 0082 (Automatische Vorschläge)

## Kontext

Der Weg zum ersten Plan soll ein Gespräch sein (docs/02 §3.7.14). Kleine und mittlere Modelle führen ein freies Gespräch nicht zuverlässig zum Ziel; deshalb entscheidet die Fachlogik, was noch fehlt, und das Modell versteht Antworten und formuliert Fragen. Gesundheitsangaben dürfen ohne Einwilligung weder gespeichert noch verwendet werden, auch nicht als Zitat in der gespeicherten Nachricht. Der Client folgt in #112.

## Entscheidung

### Datenmodell

- `OnboardingConversation` (Modul `ai`, Tabelle `onboarding_conversation`, Changeset `ai-0006-onboarding-conversation`) hängt 1:1 an einer `Conversation` (Löschen kaskadiert). Status `running`, `summary`, `confirmed`, `cancelled`; höchstens ein offenes Gespräch je Person (Teilindex `ux_onboarding_conversation_owner_id_open`).
- Der Zustand liegt als JSON in `state` (`OnboardingState`): Felder aus `OnboardingField` mit Status (`missing`, `recognized`, `uncertain`, `confirmed`, `assumed`, `consent_needed`), Wert, Sicherheit, Zitat, Zahl der Nachfragen und `changed` (stammt aus diesem Gespräch); dazu offene Frage mit Antwortvorschlägen, Widersprüche, vorgemerkte Gesundheitsstellen (nur Positionen in der Nachricht, nie der Text), Annahmen und Zähler.
- Vor der Bestätigung schreibt das Gespräch nichts in Profil oder Einstellungen.

### Ablauf je Antwort (`OnboardingTurns`)

- Antworten laufen als Agentenlauf mit Aufgabe `ONBOARDING` (`AgentRunService.sendOnboarding`, gleiche Warteschlange und Priorität wie der Chat, Ereignisstrom über `/api/ai/runs/{id}/events`, zusätzlich Ereignis `onboarding` mit Status, Art und Feld). Statt der Agentenschleife führt `OnboardingTurns` den festen Ablauf aus; es gibt keine Werkzeuge und keine Debug-Spur. Der Chat-Endpunkt schreibt nicht in ein Erstgespräch (404) und umgekehrt.
- **Extraktion:** ein Modellaufruf mit JSON-Schema (`OnboardingExtraction.schema`), danach deterministisch geprüft (`parse`): Werte außerhalb der Bereiche und Zitate, die nicht wörtlich in der Antwort stehen, entfallen. Eine Erkennung ohne Modell (`fallback`: Tage, Dauer, Wochenzeit, Ziele, Erfahrung, Jahre, Ja/Nein, „Reicht so“) ergänzt, was das Modell nicht liefert, und trägt den Ablauf, wenn das Modell ausfällt.
- **Prüfung:** Widersprüche nach festen Regeln in `OnboardingRules` (Tage mal Dauer gegen genannte Wochenzeit mit Toleranz 1,5; sich ausschließende Ziele wie Kraft und Abnehmen). Fehlt nur die Dauer, folgt sie aus Wochenzeit und Tagen. Gym-Freitext löst `OnboardingResolver` über die Gym-Suche auf (ein Treffer: festes Gym, genau benannter Anbieter: Anbieter, mehrere: Auswahlfrage, keiner: nicht gespeichert); Übungsnamen über `ExerciseService.existing`, Unbekanntes bleibt als Notiz.
- **Nächste Frage:** `OnboardingRules.next` wählt nach fester Reihenfolge (Widersprüche, unsichere Pflichtfelder, fehlende Pflichtfelder, Einwilligung, Gym-Auswahl, optionale Felder je einmal). Nach der zweiten Nachfrage gilt eine genannte Annahme („Für Erfahrung gehe ich von Einsteiger aus.“). Nach zehn Fragen oder bei „Reicht so“ folgt die Zusammenfassung. Das Modell formuliert genau eine Frage (`oneQuestion` schneidet nach dem ersten Fragezeichen ab); ohne brauchbare Antwort steht die feste Frage aus `i18n/onboarding*.properties` im Verlauf. Antwortvorschläge (Chips) baut der Server, nicht das Modell; der Client sendet den Wert des Chips.

### Gesundheitsangaben (FA-ONB-05)

- Ohne Einwilligung erkennt der Server Gesundheitsstellen ohne Modell (`healthPassages`, Teilsätze mit Beschwerden oder Körperdaten, Verneinungen zählen nicht) und schwärzt sie, bevor die Antwort an das Modell geht. Im Zustand stehen nur die Positionen; das Feld heißt „Einwilligung nötig“, ohne Wert und Zitat.
- Die Einwilligung holt eine eigene Frage ein. Erteilt wird sie nur über `POST /api/ai/onboarding/{id}/consent` mit der gezeigten Fassung (`HealthConsentService.grant`); danach werden die vorgemerkten Stellen ohne Modell in Körperbereiche übersetzt (`bodyAreas`, sonst als Freitext in `Limitation.note`). Abgelehnt, abgebrochen oder bei der Zusammenfassung offen geblieben, ersetzt der Server die Stellen in der gespeicherten Nachricht durch „[…]“ (Änderung über die Synchronisation) und sagt, dass er die Angabe nicht verwendet.

### Zusammenfassung, Korrektur, Bestätigung

- Die Zusammenfassung baut der Server aus dem Feldstand (`OnboardingTexts.summary`). **Abweichung:** Auch die Annahmen formuliert der Server aus festen Texten statt das Modell; so sind sie in beiden Sprachen prüfbar und kein Modell kann eine Annahme falsch wiedergeben.
- Korrektur per Antippen über `PUT /api/ai/onboarding/{id}/fields/{field}` (geprüft wie die Extraktion, 400 `error.ai.onboardingInvalid`; Einschränkungen nur mit Einwilligung, 403) oder im Gespräch.
- `POST …/confirm` schreibt in einer Transaktion über die Sync-Handler: Fitnessprofil, Vorlieben, Ausschlüsse, Einschränkungen (nur mit Einwilligung) und Notizen über `ProfileService.applyConversation`, Gym-Vorliebe und „Automatisch nach Leistung“ über `GymPreferenceSyncHandler` und `ProgramSettingsSyncHandler`. Nur Werte aus diesem Gespräch (`changed`) werden geschrieben, mit `clientTs` = jetzt, damit spätere Änderungen in den Einstellungen immer gewinnen (FR-24). **Abweichung:** Die Herkunft „Erstgespräch“ (`SettingProvenance`) steht je Abschnitt des Profils (Ziel, Erfahrung, Verfügbarkeit, Einschränkungen, Vorlieben), wie das Modell aus #105 sie führt, nicht je Feld; Gym-Vorliebe und Programmeinstellungen haben keine Herkunft.
- Die Zustimmung zur Standorterkennung geht nur in der Antwort an den Client zurück (Geräteeinstellung) und wird danach aus dem Zustand entfernt.
- Danach startet der erste Vorschlag (`ProgramProposals.request`, Auslöser `initial`); bei einem erneuten Gespräch nur ohne aktives Programm. Schlägt er fehl (Trainer aus, Grenze), bleiben die Angaben gespeichert. Weitere Nachrichten im bestätigten Gespräch sind Rückfragen zum Vorschlag (#108, Auslöser `follow_up`).

### Fortsetzen und erneutes Gespräch

- `POST /api/ai/onboarding` startet oder liefert das offene Gespräch, `GET …/current` liefert es (204 ohne), jedes Gerät setzt nahtlos fort.
- Gab es schon ein bestätigtes Gespräch oder stehen die Pflichtangaben im Profil, lädt ein neues Gespräch die Werte als „bestätigt“ vor, fragt nur „Was hat sich geändert?“ und stellt keine optionalen Fragen.

### Sprache, Anonymisierung, Kennzahlen, Daten

- Sprache nach App-Sprache (de, en); alle Modellaufrufe über `AiGateway.client(owner, AiTask.ONBOARDING)` und die Anonymisierung (Kanarientest deckt die Aufgabe ab).
- Kennzahlen (`OnboardingMetrics`): gestartet (erneut), Antworten (Anteil Audio, das Gerät meldet `audio`), Rückfragen bis zur Zusammenfassung, Ausgang (bestätigt, abgebrochen) und Korrekturen. Keine Inhalte in Logs.
- Datenauskunft: Abschnitt `coach.onboarding` (Stand und Zustand, Schema angepasst); nicht importiert. Kontolöschung über `CoachDataContributor`.

## Folgen

- Der Ablauf funktioniert auch mit schwachen Modellen und ohne Modell (feste Fragen, Erkennung ohne Modell); die Tests laufen mit `ReplayChatModel` (`ai/replay/0111-onboarding.json`).
- Die Erkennung von Gesundheitsstellen ohne Modell ist bewusst vorsichtig; was sie nicht erkennt, sieht das Modell ohne Einwilligung. Die Extraktion übernimmt Einschränkungen ohne Einwilligung trotzdem nie.
- Der Client (#112) zeigt Chips, Zusammenfassung mit Korrektur und die Einwilligungsfrage mit der Fassung aus `HealthDataConsent.CURRENT_VERSION`.

## Nachtrag: Prüfung vom 28.11.2026

- Ohne Einwilligung liest auch die Erkennung ohne Modell (`fallback`) nur die Antwort ohne Gesundheitsstellen; vorher wurden aus einer Stelle wie „seit 5 Jahren Knieschmerzen“ Trainingsjahre übernommen.
- Teilsätze trennen Komma und Punkt nur noch außerhalb von Zahlen; Körperdaten wie „1,80 m“ oder „82,5 kg“ gingen sonst ungeschwärzt an das Modell. „disc“ zählt nur als ganzes Wort, „oberer Rücken“ ergibt nur den oberen Rücken.
- Ein leeres Einschränkungsobjekt des Modells gilt nicht als Aussage „keine Einschränkungen“ und kann bestehende Einschränkungen bei der Bestätigung nicht mehr leeren; ein „Nein“ auf die Frage bleibt eine Aussage.
- Widerruf der Einwilligung (`HealthDataConsentRevoked`) leert in allen Erstgesprächen Einschränkungen samt Zitat; die Einwilligung im Gespräch gilt danach nicht mehr (`CoachHealthRedaction`).
- Anbieter: Korrektur per Antippen mit `{kind: "provider", id}` und die Vorbelegung im erneuten Gespräch nutzen `GymService.activeProvider` (vorher 400 bzw. „kein Gym“ in der Zusammenfassung).
- Einschränkungen ohne erkannten Körperbereich zeigt die Zusammenfassung als Freitext statt „keine“.
- Client (außerhalb #111): `gpOnlineOnly` bindet `aria-disabled` nur noch an Links; an Schaltflächen überschrieb die Host-Bindung die eigene Bindung der Vorlage (Verlauf „nicht wiederherstellbar“ aus #110, „Jetzt aktualisieren“ aus #109), was auch `history.spec.ts` unter Last scheitern ließ.
