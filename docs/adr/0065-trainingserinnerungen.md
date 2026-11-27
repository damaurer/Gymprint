# ADR 0065: Trainingserinnerungen und Benachrichtigungseinstellungen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #92 (Schritt 69 von 115), Epic #12 Benachrichtigungen und Erinnerungen
- Anforderungen: FA-NOTI-01, FA-NOTI-02, FA-NOTI-03, FA-NOTI-04 · Abnahmekriterium 5 · docs/02 §3.3 (UserProfile, UserSettings, ReminderDispatch), §3.8 · docs/03 A10 · Benutzerhandbuch 10.1
- Bezug: ADR 0021 (geplante Aufgaben, Uhr) · ADR 0026 (Einstellungen) · ADR 0027 (Datenauskunft) · ADR 0064 (Web Push)

## Kontext

Sportler wollen an ihren Trainingstagen zu einer festen Ortszeit erinnert werden, auch bei geschlossener App und auch, wenn sie reisen. Eine Erinnerung für 18:00 Uhr muss pünktlich und genau einmal kommen, auch an den Tagen der Zeitumstellung und mit mehreren Instanzen des Servers. Dazu kommen Schalter je Anlass für spätere Benachrichtigungen (Planvorschlag #108, Ablauf #109, KI-Antwort #98).

## Entscheidung

### Einstellungen (Modul `settings`)

`UserSettings` bekommt sechs Felder, synchronisiert mit „neuester gewinnt“ wie alle Einstellungen: `reminderEnabled` (Standard aus), `reminderTime` (`HH:mm`, Standard 18:00), `reminderDays` (Bitmaske, Bit 0 = Montag bis Bit 6 = Sonntag, Standard Mo/Mi/Fr), `notifyPlanProposal`, `notifyProposalExpiring`, `notifyCoachAnswer` (Standard an). Andere Module lesen sie über `UserSettingsService.notifications`. Jede Änderung (Synchronisation, Import) veröffentlicht `UserSettingsChangedEvent`, jede Änderung der Zeitzone `TimeZoneChangedEvent` (Modul `account`), beide synchron in der Transaktion.

### Planung (Modul `notification`)

- `reminder_schedule` hält je Person mit eingeschalteter Erinnerung den nächsten Zeitpunkt in UTC (`next_reminder_at`, indiziert). `ReminderService.reschedule` rechnet ihn bei jedem der beiden Ereignisse neu; ohne Erinnerung oder ohne Wochentag entfällt die Zeile.
- `ReminderTimes.next` rechnet mit `java.time`: `ZonedDateTime.of(datum, uhrzeit, zone)` verschiebt eine Uhrzeit in der Lücke der Sommerzeit auf die nächste gültige (02:30 wird 03:30) und wählt bei der Rückstellung den früheren Versatz, also nur den ersten Zeitpunkt.
- Beim Neuberechnen zählt eine Erinnerung der letzten zwei Minuten noch als offen; sonst würde eine Änderung genau um 18:00:00 (etwa das Design) die Erinnerung um 18:00 überspringen. Doppelt kommt sie dadurch nicht, siehe unten.
- Ohne Zeitzone im Profil gilt `gymprint.reminders.default-zone` (Europe/Berlin). Jedes Gerät meldet seine Zone beim ersten Start.

### Versand

- `ReminderJob` läuft jede Minute (`gymprint.reminders.cron`) mit ShedLock. Er liest fällige Zeilen und legt je Person und geplantem Zeitpunkt eine Zeile in `reminder_dispatch` an (`insert … on conflict do nothing`, eindeutiger Schlüssel `owner_id, scheduled_at`). Nur wer die Zeile angelegt hat, sendet. So kommt eine Erinnerung auch dann genau einmal, wenn zwei Läufe gleichzeitig arbeiten (ShedLock abgelaufen, zwei Instanzen mit abweichender Uhr). Danach rückt der Plan weiter, aber nur, wenn er noch auf dem gelesenen Zeitpunkt steht.
- Gesendet wird nach dem Commit über `PushDispatcher.send` mit `PushOccasion.REMINDER` an alle Geräte. Das Ergebnis steht danach im Protokoll: `sent`, `failed`, `no-devices`.
- Nachholen: Erinnerungen bis `gymprint.reminders.catch-up` (30 Minuten) nach dem geplanten Zeitpunkt werden noch gesendet. Ältere stehen als `missed` im Protokoll, der Plan springt auf den ersten Zeitpunkt im Fenster.
- Inhalt: „Zeit fürs Training“ mit dem vorgeschlagenen Plan („Heute: Tag B Pull“), Regel wie `suggestedPlan` im Client (`PlanSuggestion` im Modul `workout`, Pläne über `PlanReferences.trainable`). Ab #106 kommt der Programmtag dazu. Antippen öffnet `/?start=quick`; die Startseite setzt dann den Fokus auf den Schnellstart.
- Protokolliert werden nur Zahlen und Ergebnisse, nie Plannamen oder Texte (TNFA-05). Metriken: `gymprint.reminders` (Ergebnis) und `gymprint.reminders.delay` (Verspätung gegenüber dem geplanten Zeitpunkt), dazu die Zustellmetriken aus ADR 0064.
- Das Protokoll wird nach `gymprint.reminders.retention` (30 Tage) täglich gelöscht.

### Anlässe einzeln abschaltbar

`PushDispatcher.send` prüft vor jedem Versand den Schalter des Anlasses: `REMINDER` → `reminderEnabled`, `PLAN_PROPOSAL` → `notifyPlanProposal`, neuer Anlass `PLAN_PROPOSAL_EXPIRING` → `notifyProposalExpiring`, `COACH_ANSWER` → `notifyCoachAnswer`. Ist er aus, entsteht kein Versand. `TEST` geht immer; Kontrahenten bekommen eigene Regeln (#115 ff.).

### Zeitzone im Client

Das Gerät merkt sich seine zuletzt gesehene Zone (`localStorage`, `gp.deviceTimeZone`). Hat das Profil keine Zone, gilt die des Geräts. Ändert sich die Zone des Geräts gegenüber dem letzten Start (Reise), übernimmt die App sie mit kurzem Hinweis. Eine von Hand gewählte Zone (Einstellungen → Erinnerungen) bleibt sonst stehen. Ändern geht nur online.

### Oberfläche

Neue Gruppe „Erinnerungen“ in den Einstellungen (Benutzerhandbuch 10.1): Schalter, beim ersten Einschalten mit dem Erlaubnisablauf aus ADR 0064, sieben Chips (`gp-weekdays`), Uhrzeit als `input type="time"`, Zeitzone als Auswahl, „Test senden“, „Weitere Benachrichtigungen“ und die Zeile „Geräte“ (aus der Gruppe „App und Daten“ hierher verschoben). Hat kein Gerät der Person ein Abonnement, steht ein Hinweis, dass Erinnerungen nicht ankommen können.

### Datenauskunft

Abschnitt `reminders` (Reihenfolge `UserDataOrder.REMINDERS`, nach den Einstellungen): nächster Zeitpunkt und Protokoll. Der Import übernimmt nichts aus der Datei, sondern rechnet den Plan aus den gerade importierten Einstellungen neu. `reminder_schedule` und `reminder_dispatch` sind Tabellen ohne JPA-Entität (`ReminderStore`, JDBC); `reminder_schedule` hat `owner_id` als Primärschlüssel, `reminder_dispatch` nutzt den eindeutigen Schlüssel `ux_reminder_dispatch_owner_id_scheduled_at` statt eines eigenen `ix_…_owner_id` (führt mit `owner_id`).

## Abweichungen vom Issue

- Die Integrationstests rufen den Versand mit festen Zeitpunkten auf (`ReminderService.dispatchDue(now)`) statt über eine verstellte Uhr. Zwei Instanzen sind zwei gleichzeitige Läufe gegen dieselbe Datenbank.
- Die Zustellung auf Android und installierter iOS-App bleibt eine Handprüfung (docs/03 A10).

## Folgen

- Planvorschläge (#108, #109) und KI-Antworten (#98) senden einfach über `PushDispatcher.send`. Der Schalter wird dort geprüft.
- Programme (#106) ergänzen `PlanSuggestion` um den fälligen Trainingstag. FA-DAY-05 (an Tagen ohne Plan nicht erinnern) kommt mit dem Wochenplan.
