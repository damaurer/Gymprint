# ADR 0063: Moderation der Gym-Daten, Geräteprüfung und Gerätekatalog

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #90 (Schritt 67 von 115), Epic #11 Gyms und Geräte
- Anforderungen: FA-ADM-02, FA-ADM-07, FA-ADM-08, FA-GYM-15, FA-GYM-20, FA-HERST-07 · docs/02 §3.7.11 · Benutzerhandbuch 12.1, 12.2
- Bezug: ADR 0019 (Administration) · ADR 0032 (Prüfliste der Übungen) · ADR 0053/0056 (Gyms, Geräte) · ADR 0058 (Ausführbarkeit) · ADR 0061 (Verlauf, Rückgängig, Melden) · ADR 0062 (Homegyms)

## Kontext

Mit #88 entstehen Meldungen (`gym_abuse_report`) und Prüfpunkte der Auffälligkeitserkennung (`gym_review_item`). Mitglieder legen Gerätedatensätze an (`equipment_model`, Prüfstatus `unreviewed`). Für alle drei fehlte bisher die Seite der Administration. Dazu kommen Sperren und Zusammenführen von Gyms, der zeitlich begrenzte Ausschluss (`gym_contribution_ban`, seit #80) und die Pflege der Gerätearten, die bis jetzt fest im Code standen.

## Entscheidung

- **Moderationsbereich:** Moderationsaktionen laufen in `GymModerationScope.run(adminId, …)`, einem ThreadLocal für die Dauer der Transaktion. In diesem Bereich gelten kein Tageslimit und kein Ausschluss (`GymWriteGuard`). Verlaufseinträge tragen `by_admin` („von der Administration“ statt „von einem Mitglied“), und die Auffälligkeitserkennung läuft nicht. So nutzen Rückgängig, Zusammenführen und Korrekturen dieselben Dienste wie Mitglieder (`GymChangeReverts`, `EquipmentModelService.patch`) und bleiben im Verlauf nachvollziehbar.
- **Moderationsliste** (`GET /api/admin/gyms/moderation`, `GymModeration`): offene Meldungen mit der gemeldeten Änderung (alter und neuer Wert wie im Verlauf) und offene Auffälligkeiten, älteste zuerst. Homegyms erscheinen nie (`kind = public`).
  - „Rückgängig machen“ (`POST …/reports/{id}/revert`, bei 409 `gym-change-conflict` mit `force`) und „So lassen“ (`…/keep`, Verlaufseintrag `moderation-kept`) erledigen die Meldung mit `resolution` (`reverted`, `kept`).
  - Auffälligkeiten werden „erledigt“ oder „verworfen“ (`closed_at`).
  - Jede Aktion steht im Verlauf des Gyms und im Protokoll `admin_audit_event`, nur mit Verweisen und Zählungen.
- **Pseudonym:** Die Administration sieht Personen nur als Pseudonym `P-XXXXXX` (Tabelle `gym_moderation_subject`). Das Pseudonym ist zufällig, gespeichert und nicht aus der ID ableitbar. Es ist je Person stabil, damit sich wiederholte Auffälligkeiten erkennen lassen. Daneben zeigt die Liste die Zahl weiterer Änderungen und einen geltenden Ausschluss. Ausschließen (`POST /api/admin/gyms/bans`) geht mit Pseudonym, Grund (höchstens 500 Zeichen) und Ende, ohne Ende dauerhaft. Aufheben setzt das Ende auf jetzt. Bei der Kontolöschung wird die Pseudonym-Zeile gelöscht. In der Datenauskunft steht sie nicht, weil sie nur der Moderation dient.
- **Sperren** (`POST /api/admin/gyms/{id}/block`): Das Gym bleibt sichtbar und nutzbar, Schreibzugriffe von Mitgliedern lehnt der Server ab (schon seit #80). Eine Meldung lässt sich dabei mit `blocked` erledigen. Entsperren geht über denselben Endpunkt.
- **Zusammenführen** (`POST /api/admin/gyms/{id}/merge`, `GymMerge`), in einer Transaktion:
  - **Geräte:** Hat das Ziel schon ein Gerät mit demselben Gerätedatensatz, bleibt es ein Gerät und die höhere Anzahl gewinnt. Die Dublette bleibt im alten Gym als „entfernt“ stehen, damit Verweise gültig bleiben. Sonst zieht das Gerät ins Ziel um.
  - **Anpassungen, Verlauf und Meldungen:** Anpassungen je Gym werden mit der ID des Ziels neu angelegt. Verlauf und Prüfpunkte ziehen ins Ziel, Meldungen zum alten Gym werden mit `merged` erledigt.
  - **Verweise anderer Module:** Sie hängen sich über `GymMergeParticipant` ein: Vorlieben (festes Gym, Favoriten, zuletzt genutzt), Einheiten und aktives Training sowie Geräteeinstellungen (deren ID am Gym hängt, also neu angelegt).
  - **Altes Gym und Ziel:** Das alte Gym trägt danach `merged` mit Ziel und leitet um (ADR 0053). Das Ziel rechnet seine Ausführbarkeit neu (`markDue`).
  - **Ablehnung:** Gleiches Gym, ein schon zusammengeführtes Gym und ein nicht aktives Ziel ergeben 409 `gym-merge-target`. Homegyms ergeben 404.
  - **Programme:** Ein Programm-Modul gibt es noch nicht. Es hängt sich später als weiterer Teilnehmer ein.
- **Geräteprüfung** (`EquipmentAdmin`): Neue Gerätedatensätze erscheinen in der Prüfliste der Administration neben den Übungen (`GET /api/admin/equipment-models/review`). Je Eintrag zeigt die Liste das erste Gym, ähnliche Datensätze als Vorschlag und, ob deren Gewichtsbereich abweicht.
  - **Aktionen:** Freigeben, Korrigieren (auch Übungen entfernen, das darf nur die Administration), Zusammenführen und Verwerfen. Alle setzen den Prüfstatus und erledigen den Prüfpunkt im Katalog.
  - **Zusammenführen:** Die Übungen beider Datensätze werden vereinigt. Gym-Geräte hängen auf das Ziel um, abweichende Gewichte bleiben als `*_custom` am Gerät. Jedes betroffene Gym bekommt einen Verlaufseintrag `equipment-model-replaced` und rechnet neu. Der alte Datensatz trägt `merged` mit `merged_into_id`; Übernehmen (`adopt`) und Ergänzen durch Mitglieder folgen der Weiterleitung (offline vorbereitete Änderungen landen am Ziel).
  - **Verwerfen:** nur ohne Gym-Geräte, sonst 409 `equipment-model-in-use`. Einen verworfenen Datensatz können Mitglieder weder übernehmen noch ergänzen (409 `equipment-model-not-reviewable`).
  - **Sperren gegen Überschreiben:** Alle Aktionen prüfen die Version (409 `error.conflict`).
- **Gerätekatalog** (MVP, `GET/PUT /api/admin/equipment-types`): Die Arten bekommen pflegbare Spalten: Equipment-Klassen der Bibliothek für die Vorsortierung, Gewichtsart und Standardbereich. Startwerte kommen aus dem bisherigen Enum. `GET /api/equipment-types` liest aus der Datenbank. **Abweichung vom Issue:** Die Namen der Arten bleiben in den Übersetzungsdateien, weil Oberflächentexte nur dort stehen (CLAUDE.md). Neue Arten kommen weiter über eine Änderung im Code. Gerätedatensätze der Mitglieder lassen sich im Katalog suchen (auch verworfene und zusammengeführte), korrigieren, freigeben und verwerfen.
- **Meine Mitwirkung** (`GET /api/account/gym-contribution`): Die Person sieht, wie viele Geräte sie bestätigt und wie viele sie gepflegt hat (verschiedene Geräte mit eigenen Änderungen). Die Zahlen sieht nur sie selbst, unter „Einstellungen“ → „Mein Gym“. Sie sind nur online abrufbar und nicht im Spiegel.
- **Kennzahlen:** `gymprint.gym.abuse-reports.open` (seit #88), `gymprint.gym.abuse-reports.oldest-age` (Sekunden), `gymprint.gym.moderation.actions{action}` (Zähler je Aktion, Tageswerte über die Rate). Die Startseite der Administration zeigt offene Punkte je Bereich (`moderation`, `review`, `catalog`). Gleiche Schlüssel aus mehreren `AdminArea`-Beans werden addiert.
- **Oberfläche:**
  - **Bildschirme:** `/admin/moderation` mit Meldungen (Vorher und Nachher als Tabelle), Auffälligkeiten, Gym-Suche mit Sperren und Zusammenführen und Ausschlüssen. `/admin/catalog` mit Arten und Datensätzen. Die Prüfliste `/admin/review` hat zusätzlich die Art „Geräte“.
  - **Sheets:** `BanSheet`, `GymPickSheet`, `EquipmentModelSheet`, `EquipmentPickSheet` und `EquipmentTypeSheet`.
  - **Verlauf:** Die Wertdarstellung des Verlaufs teilen sich Verlauf und Moderation (`features/gyms/gym-change-text.ts`). Die fünf neuen Verlaufsarten zeigt der Verlauf ohne Feldliste (`MODERATION_KINDS`).

## Folgen

- Zusammenführen lässt sich nicht rückgängig machen. Die Oberfläche fragt deshalb nach.
- Wer ein Gerät im alten Gym als Dublette hatte, sieht dort ein entferntes Gerät. Das Gym leitet ohnehin weiter.
- Ein Programm-Modul muss `GymMergeParticipant` umsetzen, sonst verweisen seine Daten weiter auf das alte Gym. `GymReferences.target` folgt der Weiterleitung aber auch dann.
