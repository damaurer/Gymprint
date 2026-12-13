# ADR 0119: Falsch zugeordnete Geräte aus einem Gym entfernen

- Status: angenommen
- Datum: 13.12.2026
- Anforderungen: FA-GYM-13, FA-GYM-14, FA-ADM-08
- Bezug: ADR 0056 (Geräte), ADR 0060 (Pflege nebenbei, E-18), ADR 0061 (Verlauf, Rückgängig), ADR 0063 (Moderation)

## Kontext

Geräte landen auch versehentlich in einem Gym, etwa durch eine falsche Auswahl, eine Vorlage oder ein Foto (ADR 0109). Bisher konnte jede Person mit Pflegerecht ein solches Gerät über „Rückgängig“ im Verlauf sofort für alle entfernen, und eine einzelne Meldung „nicht mehr da“ entfernte es nach 48 Stunden ohne Widerspruch. Maurer hat am 13.12.2026 festgelegt: Die Administration darf ein Gerät immer entfernen, eine Person nur, wenn sie es selbst hinzugefügt hat, sonst nur, wenn mehrere Personen dafür stimmen. Auf der Entscheidungskarte hat er zwei Stimmen von Personen gewählt, die das Gym als festes Gym oder Favorit haben.

## Entscheidung

- **Sofort entfernen** („Aus dem Gym nehmen“, Aktion `remove`) darf, wer das Gerät hinzugefügt hat: die Person des jüngsten nicht zurückgenommenen Eintrags `equipment-added` ohne `by_admin` (`EquipmentStore.addedBy`, nur intern). Wie bisher auch bei nie bestätigten Geräten (Kopie, ADR 0056) und im Homegym für alle, die es pflegen dürfen. Der Verlauf schreibt `equipment-removed` mit Grund `own` bzw. `unverified`; Zähler `gymprint.gym.equipment.removals` mit `way`.
- **Administration:** `POST /api/admin/gyms/equipment/{id}/remove` (`GymEquipmentService.removeByAdmin` in `GymModerationScope.run`): sofort, ohne Tageslimit, im Verlauf „von der Administration“ mit Grund `admin`. Im Client sehen Personen mit `ROLE_ADMIN` in Geräteliste und Bearbeiten „Als Administration entfernen“ (nur online, mit Rückfrage).
- **Abstimmung:** Für alle anderen ist „Aus dem Gym nehmen“ bzw. „Falsch zugeordnet“ eine Meldung „nicht mehr da“. Sie gilt für die Person sofort. Für alle wirksam wird sie, sobald `gymprint.gym.reports.removal-votes` (Startwert 2) verschiedene Personen mit Bezug zum Gym so gemeldet haben; Bezug heißt festes Gym oder Favorit (`EquipmentStore.removalVotes`, SQL über `user_gym_preference`/`user_gym_favorite`). Stimmen ohne Bezug gelten nur für die eigene Person. Es gibt keine Wartezeit mehr für „nicht mehr da“: der stündliche Lauf macht nur noch „defekt“ wirksam. Wirksam heißt Status `removed`, Verlauf `equipment-status-changed` mit Grund `voted`.
- **Widerspruch:** „Stimmt“, „Läuft wieder“ oder eine erfolgreich trainierte Übung am Gerät durch eine andere Person schließen die offenen Stimmen wie bisher (ADR 0060).
- **„Defekt“ bleibt E-18:** zwei Personen, die das Gerät als nicht nutzbar melden (defekt oder nicht mehr da), machen „defekt“ sofort wirksam, sonst nach 48 Stunden. Die Stimmen zum Entfernen bleiben dabei offen.
- **Rückgängig:** Ein `equipment-added` oder `equipment-restored` zurückzunehmen entfernt das Gerät. Außerhalb von Homegyms dürfen das nur die Administration und wer es hinzugefügt hat (403 `gym-equipment-removal-not-allowed`, `error.gym.removalNotAllowed`).
- **Antwort:** Jedes Gerät trägt für die lesende Person `removable` (sofort), `removalVoter` (ihre Stimme zählt), `removalVotes` und `removalVotesNeeded`; nie, wer hinzugefügt oder gestimmt hat. Der Client entscheidet über `canRemoveAtOnce` (`core/gyms/equipment-upkeep.ts`), Texte über `EquipmentText.report`.

## Folgen

- Ein einzelnes Mitglied kann ein Gerät nicht mehr allein für alle entfernen, auch nicht über die Zeit oder den Verlauf. Wer ein Gym nicht als festes Gym oder Favorit hat, kann nicht mitentscheiden; Missbrauch durch neue Favoriten bleibt über Tageslimit, Auffälligkeiten (`many_removals`) und Moderation begrenzt.
- Eine einzelne Stimme bleibt offen, bis eine zweite kommt oder jemand widerspricht. Die meldende Person sieht das Gerät in dieser Zeit nicht mehr.
- Entfernen bleibt umkehrbar: Wiederherstellen über den Verlauf ist für alle mit Pflegerecht möglich.
- Keine neue Tabelle: Stimmen sind die offenen Meldungen `removed` in `equipment_status_report`, bei Kontolöschung bleibt die Meldung ohne Person (zählt dann nicht mehr).
