# ADR 0058: Ausführbarkeit von Übungen je Gym

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #85 (Schritt 62 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-GYM-05, FA-GYM-06 · FR-11, FR-16 · Abnahmekriterium 27
- Bezug: ADR 0053 (Gyms) · ADR 0056/0057 (Geräte) · ADR 0045 (Ersetzen im Training) · ADR 0023 (Änderungsfolge) · ADR 0021 (geplante Aufgaben)

## Kontext

Mit #83/#84 gibt es Geräte mit Übungen je Gym. Gymprint soll daraus die im Gym ausführbaren Übungen ableiten (FR-11): auf der Gym-Seite, beim Einrichten, als Filter in der Übungsauswahl und bei den Ersatzvorschlägen im Training. Spätere Module (Programme, KI-Trainer) brauchen dieselbe Menge auf dem Server und ein Ereignis, wenn sie sich ändert. Mitglieder sollen Übungen je Gym ergänzen oder ausschließen können, ohne den gemeinsamen Gerätedatensatz zu ändern.

## Entscheidung

- **Regel FR-11 an einer Stelle je Seite:** `ExecutabilityRules` (Server) und `core/gyms/executability.ts` (Client), beide gegen `docs/formate/ausfuehrbarkeit-fixtures.json` getestet. Eine gelistete Übung (öffentlich, aktiv, geprüft oder ungeprüft) ist ausführbar, wenn sie Körpergewicht ist, an einem verfügbaren Gerät hängt oder im Gym ergänzt ist. Eine Ergänzung mit Gerät folgt dessen Status, ohne Gerät gilt sie immer. Ausschlüsse gehen immer vor: im ganzen Gym oder nur an einem Gerät. Ergebnis je Übung: Geräte (sortiert) und `anywhere`. Neue Regeln zuerst als Fall in der Fixture-Datei.
- **Ersatzvorschläge (FR-16):** Dieselbe Bibliothek ordnet Kandidaten (gleiches Muster 2 Punkte, gleiche primäre Muskelgruppe 1 Punkt, dann weitere gemeinsame Muskelgruppen, dann Name). Im Training stehen die im eigenen Gym ausführbaren zuerst (`replacementCandidates(…, executable)`), die übrigen füllen bis acht auf. `POST /api/gyms/{id}/plan-check` liefert je Planübung „ausführbar“ samt Geräten und bis zu drei ausführbare Ersatzübungen (höchstens 100 Übungen je Anfrage).
- **Anpassungen `gym_exercise_override`:** gemeinsame Daten wie Geräte (lesen über `GymAccessPolicy`, schreiben über `GymWriteGuard`, Verlauf über `GymChangeService`, Änderungsfolge im Bereich `gym:<id>`, Entität `gym-exercise-override`, nur `COMMUNITY`). Die ID ist aus Gym, Übung und Gerät abgeleitet (`ExerciseOverrideIds`, Client `exerciseOverrideId`), damit dasselbe Setzen offline auf zwei Geräten dieselbe Zeile trifft. `kind` leer hebt auf, die Zeile bleibt (Version zählt weiter). Ergänzen geht wie an einem Gerät über `ExerciseService.shareForEquipment`. `ExerciseOverrideUsage` meldet Verwendungen, hängt beim Zusammenführen um und räumt beim Löschen auf.
- **Materialisiert auf dem Server:** `gym_executable_exercise` hält das Ergebnis, `gym_executability` Stand, Fälligkeit (`due_at`) und Bibliotheksversion. Jede Änderung an Geräten, Datensätzen oder Anpassungen merkt das Gym in derselben Transaktion vor (`GymExecutability.markDue`, Entprellung `gymprint.gym.executability.debounce`, frühester Termin bleibt). Die geplante Aufgabe (`cron`, ShedLock `gym-executability`) rechnet fällige Gyms in Stapeln (`batch-size`) nach, ebenso Gyms mit älterer Bibliotheksversion (globale Änderungen). Wer liest, bekommt nie einen veralteten Stand: ein fälliges Gym wird beim Lesen zuerst nachgerechnet. Je Gym sperrt eine Zeilensperre, damit es nur einmal gerechnet wird.
- **Ereignis `GymExecutabilityChanged`:** über die Outbox (`DomainEvents.publish`) mit hinzugekommenen und weggefallenen Übungen, genau einmal je Neuberechnung mit Unterschied. Die erste Berechnung eines Gyms meldet nichts (es gab vorher keinen Stand). Ohne Eigentümer (`ownerId` leer), weil Gyms gemeinsame Daten sind.
- **Eigene Meldungen gelten sofort (FR-11):** Beim Lesen für eine Person werden Geräte, die sie selbst als defekt oder nicht mehr da gemeldet hat, abgezogen (`forViewer`). Im Client steckt das im Status des lokalen Geräts.
- **Client rechnet selbst:** Abweichend von „Spiegel der ausführbaren Übungen“ im Issue spiegelt der Client nur die Anpassungen (Tabelle `gym-exercise-override`, Schema 13, Abhängigkeit nach `gym`, `gym-equipment`, `exercise`) und rechnet mit der gemeinsamen Regel aus Geräten, Anpassungen und Bibliothek auf dem Gerät (`ExecutabilityService`). So stimmt das Ergebnis offline und sofort nach jeder eigenen Änderung, und es gibt keinen zweiten Spiegel, der hinter dem Bestand herläuft. Eigene, nicht geteilte Übungen zählen nur im Client mit (der Server kennt sie für andere nicht).
- **Oberfläche:** Reiter „Ausführbare Übungen“ (`gp-executable-list`, Suche, Muskelgruppen, „über …“ bzw. „ohne Gerät“, „Hier nicht möglich“, ausgeschlossene zugeklappt mit „Wieder zulassen“); beim Einrichten Zähler „… · N Übungen ausführbar“ und ab Tablet die Liste daneben; in `GeraetBearbeiten` „Ausschließen“ je Übung (nur an diesem Gerät in diesem Gym) und beim Ergänzen die Wahl „Für dieses Gerät überall“ oder „Nur in diesem Gym“. Die Übungsauswahl (Plan, Training) hat als ersten Chip „In meinem Gym ausführbar“; ohne festes Gym fehlt er mit Hinweis. „Mein Gym“ ist bis #86 das feste Gym.
- **Messung:** Zeitmesser `gymprint.gym.executability.recalculation`, Zähler `gymprint.gym.executability.changed`. Die Regel rechnet 150 Geräte deutlich unter 200 ms (Test in `ExecutabilityRulesTest`).

## Folgen

- Wird ein lokal angelegtes Gym als Dublette übernommen oder verworfen, fallen seine noch nicht übertragenen Anpassungen weg; Geräte hängt `COMMUNITY_RULES.gym.adopt` weiter um.
- #86 (aktuelles Gym) ersetzt „mein Gym“ im Filter; #87 macht Meldungen für alle wirksam, die Regel bleibt.
- Programme und KI-Trainer lesen die Menge über `GymExecutability.executable` bzw. hängen sich an `GymExecutabilityChanged`.
