# ADR 0055: Gyms im Client (Suche, Seite, Anlegen, Spiegel)

- Status: angenommen
- Datum: 27.11.2026
- Teilweise abgelöst durch: ADR 0115 (keine Adressvorschläge und keine Rückwärtssuche; „Meinen Standort verwenden“ übernimmt den Standort als Koordinaten des Gyms)
- Aufgabe: #82 (Schritt 59 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-GYM-17 · TNFA-05
- Bezug: docs/02 §3.6 (Offline), docs/04 §5.18 · ADR 0023 (Synchronisation), ADR 0024 (lokale Datenbank), ADR 0025 (Abgleich), ADR 0053 (Gyms), ADR 0054 (Geokodierung)

## Kontext

Mit #82 bekommt der Client die Bildschirme `GymSuche`, `Gym` und `GymNameOrt` sowie „Mein Gym“ in den Einstellungen. Gyms sind gemeinsame Daten mit eigener Änderungsfolge je Bereich (ADR 0053). Bisher kannte der Client nur Daten der Person. Gyms sollen offline angelegt werden können. Dabei kann der Server das Anlegen mit einer Dublette, dem Tageslimit oder einem Ausschluss beantworten, und das zeigt sich erst bei der Übertragung.

## Entscheidung

- **Zwei Folgen im Abgleich:** `SyncService` führt neben `since` (Person) den Stand `scopeSince` (Zustand `scope` in `sync-state`) und wendet `changes` und `scopeChanges` an. Fehlt einer der beiden Stände (etwa nach einem Update von einer älteren Fassung), lädt der Client die Erstbefüllung neu, statt eine Folge von vorn zu lesen.
- **Spiegel:** Dexie-Version 11 mit den Tabellen `gym` (`id, providerId`) und `gym-preference`. Die Erstbefüllung und die Bereichsänderungen liefern nur Gyms im Umfang von `GymMirror`. Ändert sich der Umfang (neues festes Gym, anderer Anbieter, Favorit), holt die Nachbereitung `gymMirrorFollowUp` (Hook `SYNC_FOLLOW_UPS`) einmal `GET /api/gyms/mirror` und ersetzt den Spiegel. Gyms mit offener Operation bleiben dabei stehen. Ausgelöst wird das nur, wenn sich die bestätigte Version der Vorlieben geändert hat (Meta `gymMirror`). `GymDto` liefert dafür zusätzlich `updatedAt` und `mergedIntoId`. Die Suche online geht an den Server, offline und bei 5xx an den Spiegel, mit Hinweis.
- **Anlegen immer über die Warteschlange:** Auch online legt der Client ein Gym als `op: COMMUNITY` an. So gibt es nur einen Weg, und eine Dublette, die erst bei der Übertragung auffällt, wird gleich behandelt. Die Vorlieben (`gym-preference`) hängen von Gyms ab (`ENTITY_DEPENDENCIES`): Sie werden erst gesendet, wenn das Gym übertragen ist, sonst würde der Server den Verweis ablehnen.
- **Dublette:** Ein `CONFLICT` auf eine Community-Operation löscht den Eintrag nicht, sondern lässt ihn als `failed` stehen und legt einen Konflikt an. Das Konflikt-Sheet (`gymConflictPresenter`, über `ConflictChoiceService`) bietet „Vorhandenes Gym übernehmen“ und „Trotzdem anlegen“ an. Übernehmen hängt über `CommunityRule.adopt` lokale Verweise um, also festes Gym und Favoriten in `gym-preference` sowie offene Patches in der Warteschlange, und löscht das lokale Gym. „Trotzdem anlegen“ sendet erneut mit `createDespiteDuplicates` und neuem Idempotenzschlüssel. Die Regeln je Entität stehen in `COMMUNITY_RULES`.
- **Später erneut senden:** `REJECTED` mit `error.gym.dailyLimit` oder `error.gym.banned` (`RETRY_LATER_ERRORS`) behält das Gym auf dem Gerät. Der Eintrag bekommt einen neuen Idempotenzschlüssel, weil der Server das Ergebnis unter dem alten gespeichert hat, und `notBefore`: beim Tageslimit die nächste Mitternacht UTC, beim Ausschluss 24 Stunden. Die Gym-Seite erklärt den Zustand verständlich. Andere Ablehnungen bieten „Verwerfen“ an.
- **Standort nur einmal:** „In der Nähe“ und „Meinen Standort verwenden“ fragen den Standort über `CURRENT_LOCATION` je Abfrage ab. Er wird auf drei Nachkommastellen gerundet, nur im Body gesendet und nie gespeichert. Die dauerhafte Zustimmung zur Gym-Erkennung folgt mit #86.
- **Adressvorschläge:** Bei Vorschlägen der Art Ort, Stadtteil, Kreis, Land oder Postleitzahl übernimmt `GymNameOrt` nur Postleitzahl, Ort und Land. Koordinaten und Straße übernimmt es dann nicht, weil ein Ortsmittelpunkt für die Gym-Erkennung zu ungenau wäre. Fehlende Koordinaten trägt der Server nach (ADR 0054).
- **Kein lokaler Exportabschnitt:** Gyms sind keine Daten der Person; `gym-preference` exportiert der Server. `LOCAL_EXPORT_SECTIONS` bleibt unverändert.

## Abgrenzung

- Die Geräteliste und die ausführbaren Übungen zeigen bis #83 bis #85 einen leeren Zustand. „Als Kopie eines anderen Gyms starten“ wählt bis #84 nur die Vorlage aus.
- Das Menü der Gym-Seite (Stammdaten, Verlauf, Melden) kommt mit #88. Die Routen `:id/edit` und `:id/history` sind Platzhalter.

## Folgen

- Weitere gemeinsame Daten mit Community-Operationen (Geräte, #83/#84) tragen eine `CommunityRule` und bei Bedarf einen Presenter ein und melden Abhängigkeiten in `ENTITY_DEPENDENCIES`.
- #86 (Gym-Erkennung) nutzt den Spiegel und `distanceMeters`. #88 erweitert die Gym-Seite um das Menü.
