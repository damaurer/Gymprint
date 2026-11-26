# ADR 0031: Eigene Übungen, Vorschlag für alle und Duplikatprüfung

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #56 (Schritt 33 von 115), Epic #7 Übungsbibliothek
- Anforderungen: FA-EXER-05, FA-EXER-06, FA-EXER-07, FA-EXER-10, FA-EXER-14 · Klärung #23 Punkt 11
- Bezug: docs/01 §4.7 · docs/02 §3.2, §3.6 · docs/04 §5.9 · ADR 0018 (Eigentümerprinzip), ADR 0023 (Synchronisation), ADR 0027 (Datenauskunft und Kontolöschung), ADR 0029 (Bibliothek auf dem Server), ADR 0030 (Bibliothek im Client)

## Kontext

Sportler legen Übungen an, die im Grundbestand fehlen, oder kopieren eine vorhandene als eigene Variante. Eigene Übungen müssen offline anlegbar, änderbar und löschbar sein und auf allen Geräten der Person erscheinen. Wer will, schlägt eine eigene Übung für alle vor; sie ist dann sofort für alle auffindbar, aber als ungeprüft gekennzeichnet, bis die Administration sie prüft (#57). Doppelte Übungen sollen möglichst gar nicht erst entstehen.

## Entscheidung

### Eine Tabelle mit nullbarem Eigentümer

- Eigene Übungen liegen in derselben Tabelle `exercise` wie der Grundbestand (`exercise-0004`): neue Spalte `owner_id` (nullbar, `fk_exercise_user_profile`, `ix_exercise_owner_id`) und `field_clock` für „neuester gewinnt je Feld“. Eine Prüfregel `ck_exercise_owner` hält fest: private Übungen haben immer einen Eigentümer, der Grundbestand nie.
- Eine eigene Tabelle hätte Suche, Gesamtabzug, Detail, Pläne (#59) und das spätere Zusammenführen (#57) doppelt gebraucht; ein Vorschlag wäre ein Umzug zwischen Tabellen gewesen.
- `Exercise` erbt deshalb nicht von `OwnedEntity`, sondern implementiert `OptionallyOwned` (Untertyp der neuen Schnittstelle `Owned`, die auch `OwnedEntity` implementiert). ArchUnit nimmt `OptionallyOwned` von der Regel „Entitäten mit `ownerId` erben von `OwnedEntity`“ aus; `EntitySyncHandler` verlangt nur noch `AbstractEntity & Owned`. Das Repository bleibt ein schmales `Repository` ohne `JpaRepository`: Übungen für alle liest `findByIdAndVisibility`, eigene nur Methoden mit `OwnerId`.
- Eigene Übungen bekommen die Herkunft `member`, Sichtbarkeit `private`, Prüfstatus `unreviewed`, Quelle und Lizenz `member` und den Slug `ex-<uuid>`. Der Slug ist so über alle eindeutig, ohne dass der Name eine Kollision auslösen oder verraten könnte, dass jemand eine gleichnamige Übung hat.

### Synchronisation und Löschschutz

- `ExerciseSyncHandler` (Entität `exercise`, `FIELD_LATEST_WINS`) synchronisiert die bearbeitbaren Felder: Namen, Beschreibungen, Aliasnamen, Kategorie, Bewegungsmuster, Equipment, Muskelgruppen (die erste ist die Hauptmuskelgruppe), Schwierigkeit, Standard- und weitere Erfassungsarten, einseitig. Fehlen Pflichtfelder, weist der Server die Operation ab (`error.validation`).
- Der Snapshot und `GET /api/sync/changes` enthalten nur die Übungen der Person. Eigene Übungen ändern die Bibliotheksversion nicht (die Trigger aus ADR 0029 zählen nur `public`).
- Löschen prüft den Erweiterungspunkt `ExerciseUsage` (Server) bzw. `EXERCISE_USAGE` (Client): Pläne (#59), Trainings (#62), Gyms und Programme melden dort ihre Verwendungen. Ist die Übung verwendet, lehnt der Server mit 409 `error.exercise.inUse` ab, und der Client löscht gar nicht erst, sondern nennt die Verwendung. Noch meldet kein Modul etwas; die Tests nutzen eine Attrappe.
- `ExerciseMergeParticipant` ist der Erweiterungspunkt für #57: Module mit Verweisen auf Übungen hängen sie beim Zusammenführen um.

### Vorschlag für alle

- „Für alle vorschlagen“ ist ein REST-Aufruf `POST /api/exercises/{id}/proposal` (nur online, `gpOnlineOnly`, `@RateLimited` `exercise-proposal`), keine Sync-Operation: Er braucht die Duplikatprüfung auf dem Server und ändert, was alle sehen. Der Client gleicht vorher ab; liegt die Übung noch in der Warteschlange, bittet er, den Abgleich abzuwarten.
- Der Vorschlag setzt Sichtbarkeit `public` und Prüfstatus `unreviewed`. Die Übung ist damit sofort in Suche, Detail und Gesamtabzug für alle, gekennzeichnet als „Mitglieder, ungeprüft“; die Bibliotheksversion steigt über die Trigger.
- Danach ist die Übung für die Person **nicht mehr änderbar und nicht löschbar** (409 `error.exercise.proposed`). Andere planen schon mit ihr; Änderungen gehören zur Prüfung in der Administration (#57). Die Person sieht im Detail einen Hinweis und kann die Übung als eigene Variante kopieren.
- Die Person bleibt Eigentümer des Vorschlags, bis sie ihr Konto löscht. Dann wird `owner_id` geleert (Klärung #23 Punkt 11), private Übungen werden gelöscht.

### Duplikatprüfung

- Auf dem Gerät prüft das Formular während der Eingabe beider Namen über `ExerciseSearchIndex.similar` gegen alle sichtbaren Übungen (Spiegel und eigene): Trigramm-Ähnlichkeit wie `pg_trgm` (Wörter mit zwei Leerzeichen davor und einem danach) über die normalisierten Namen und Aliasnamen, Schwelle 0,55, höchstens drei Vorschläge. „Bankdruecken“ findet so „Bankdrücken“, auch ohne Verbindung.
- Auf dem Server prüft `GET /api/exercises/{id}/similar` vor dem Vorschlag gegen alle Übungen für alle (`strict_word_similarity`, Schwelle 0,6, höchstens fünf). Der Vorschlag selbst prüft noch einmal und antwortet mit 409 `error.exercise.similarExists`, solange die Person nicht `ignoreSimilar` schickt; so gehen auch Vorschläge, die inzwischen dazugekommen sind, nicht unter.
- Beide zeigen „Meinst du …?“ mit „Diese verwenden“ (öffnet die vorhandene Übung). Wer trotzdem will, legt an bzw. wählt „Trotzdem vorschlagen“. Die Schwellen sind bewusst eher großzügig: Ein überflüssiger Vorschlag kostet einen Blick, eine doppelte Übung später ein Zusammenführen.

### Client

- Neue lokale Tabelle `exercise` (Schema-Version 5), geschrieben über `LocalStore.write` und die Warteschlange (`OwnExerciseService`). `ExerciseLibraryService.exercises()` legt die eigenen Übungen über den Spiegel; bei gleicher ID gewinnt die eigene (lokale Änderungen sind neuer, auch an einem eigenen Vorschlag vor dem nächsten Abgleich). `ownIds()` sagt, welche Übungen der Person gehören.
- `UebungNeu` (`/exercises/new`, `/exercises/:id/edit`, Kopie über `?copy=<id>`, Vorbelegung über `?name=`): Felder untereinander, Name in der App-Sprache als Pflicht und in der anderen Sprache optional (ohne Angabe gilt derselbe Name), Muskelgruppen und Equipment als Auswahl-Chips, die zuerst gewählte Muskelgruppe ist die Hauptmuskelgruppe. Eine Kopie übernimmt alle Felder und hängt „(Variante)“ an den Namen in der App-Sprache.
- Bibliothek: Schaltfläche „Neue Übung“ über der Liste, im leeren Zustand „Selbst anlegen“ mit dem Suchtext als Namen. Kennzeichen „eigen“ für private Übungen.
- `UebungDetail`: eigene Übungen mit „Bearbeiten“, „Für alle vorschlagen“ und „Löschen“ (Rückfrage über `ConfirmService`), alle übrigen mit „Als eigene Variante kopieren“.
- „Beschreibung generieren“ (FA-EXER-08) kommt mit dem KI-Trainer (#102).

### Datenauskunft und Import

- `ExerciseDataContributor` (Abschnitt `exercises`, Typ `exercise`, Reihenfolge `UserDataOrder.EXERCISES` vor den Plänen) exportiert alle Übungen der Person, auch vorgeschlagene, mit Sichtbarkeit und Prüfstatus. Der Client exportiert ohne Verbindung dieselben Felder aus der lokalen Tabelle.
- Der Import legt Übungen immer als private an; Vorschläge macht nur die Person selbst. Gehört die ID schon der Person, zählt die Übung als vorhanden oder Konflikt; ist sie anderweitig vergeben, bekommt die Übung eine neue ID (Verweise darauf gleicht der Import der Pläne ab, #94).

## Folgen

- #57 prüft Vorschläge in der Administration, ändert sie und führt Doppelte über `ExerciseMergeParticipant` zusammen.
- #59 (Pläne), #62 (Training) und weitere Module melden Verwendungen über `ExerciseUsage` und `EXERCISE_USAGE` und verweisen auf eigene Übungen wie auf den Grundbestand.
- #94 gleicht beim Import Verweise auf Übungen mit neuer ID ab.
- #102 ergänzt „Beschreibung generieren“ im Formular und „Trainer fragen“ im leeren Zustand; Übungen des Agenten (Herkunft `agent`) nutzen dieselbe Tabelle.
- Umgesetzt mit #57 in ADR 0032: Prüfliste, Ablehnen (für den Ersteller wieder privat, nicht erneut vorschlagbar, 409 `error.exercise.rejected`), Zusammenführen über `ExerciseMergeParticipant`, Zeitpunkt des Vorschlags `proposed_at`.
