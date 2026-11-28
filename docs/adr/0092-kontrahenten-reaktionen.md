# ADR 0092: Reaktionen im Kontrahenten-Modus mit geschlechtsangepassten Texten

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #119, Epic Kontrahenten-Modus (#19)
- Anforderungen: FR-35, FA-RIVAL-12 bis FA-RIVAL-15, TNFA-05, TNFA-15 · docs/02 §3.8a · docs/04 §5.24 · Benutzerhandbuch 11.14, 11.15
- Bezug: ADR 0088 (Modul, Einwilligung) · ADR 0091 (Mitteilungen und Zustellung) · ADR 0064 (Web Push) · ADR 0078 (`ProfileService.textVariant`) · ADR 0024/0025 (Warteschlange)

## Kontext

Auf eine Mitteilung (Trainingsstart, Bestleistung) soll die empfangende Person mit einem Tippen reagieren können: im Verlauf über das Reaktionsblatt oder direkt aus der Benachrichtigung, auch offline. Der Text soll zur Person passen, die die Reaktion bekommt („Hol dir den Sieg, Kämpferin!“), ohne dass das Geschlecht je das Profil-Modul oder den Server verlässt. Was in der Vorschau steht, muss genau so ankommen, auch wenn sich die Angabe danach ändert (FR-35).

## Entscheidung

### Vorlagen und Reaktionen

- `rival_reaction_template` (global): Anlass `started` oder `record`, Reihenfolge, Emoji, aktiv und sechs Texte (`de`/`en` × `neutral`/`female`/`male`). Grundbestand per Liquibase (`rival-0004-rival-reaction-templates`, je Anlass vier); die Pflege durch die Administration folgt mit #121 (`AdminReaktionen`), wie in #119 vorgesehen. Inaktive Vorlagen bleiben für bestehende Reaktionen lesbar, weil die Reaktion ihren Text kopiert.
- `rival_reaction`: höchstens eine je Mitteilung und Person (`ux_rival_reaction_event_id_owner_id`). Sie speichert Vorlage, ausgelieferte Fassung (`variant`), Emoji und die Texte **beider Sprachen** dieser Fassung als Kopie. So zeigt die empfangende Person auch nach einer Profil- oder Sprachänderung genau den Text der Vorschau, und ein Sprachwechsel der Empfängerin bleibt möglich. Ändern ersetzt die Zeile (`version` + 1), Zurücknehmen löscht sie. Reaktionen auf Reaktionen gibt es nicht (nur Mitteilungen sind Ziel).
- Fassung und Sprache bestimmt der Server für die **empfangende** Person (Absender der Mitteilung): `ProfileService.textVariant` (ohne Angabe oder „divers“ neutral) und ihre Spracheinstellung (sonst Deutsch). `GET /api/rivals/events/{id}/reaction-options` liefert nur fertige Texte, nie die Fassung oder das Geschlecht (`RivalReactionOptions`).

### Zugriff und Grenzen

- Reagieren darf nur, wer die Mitteilung zugestellt bekam (`rival_delivery`), sie nicht selbst erzeugt hat und sie über `RivalAccessPolicy.canRead` lesen darf; sonst 404. Setzen verlangt einen aktiven Modus (`requireActive`), die Auswahl nur die Einwilligung (pausiert sichtbar, aber gesperrt).
- Höchstens 30 Reaktionen je Stunde und Person (`gymprint.rival.reactions.per-hour`), gezählt in `rival_reaction_send`, damit die Grenze für REST und Warteschlange gleich gilt; darüber 429 `error.rival.reactionLimit` mit `Retry-After`. Der Client führt den Schlüssel in `RETRY_LATER_ERRORS` und sendet zehn Minuten später erneut. Erneutes Wählen derselben Vorlage zählt nicht und sendet nichts.
- Abweichend von `@RateLimited` liegt die Grenze in der Datenbank, weil die meisten Reaktionen über `POST /api/sync/push` und den Service Worker ankommen, nicht über den eigenen Endpunkt.

### Schreiben im Client und aus der Benachrichtigung

- Synchronisierte Entität `rival-reaction` (ID = Mitteilung, `RivalReactionSyncHandler`, `FIELD_LATEST_WINS`): `CREATE`/`UPDATE` mit `templateId`, `DELETE` nimmt zurück. Ist die Mitteilung nicht mehr erreichbar (Verbindung beendet, blockiert, gelöscht), wird die Operation verworfen (`DISCARDED`), statt die Warteschlange zu blockieren. `PUT`/`DELETE /api/rivals/events/{id}/reaction` gibt es zusätzlich wie in docs/02 beschrieben; die App selbst schreibt immer lokal über `LocalStore.write`.
- Benachrichtigungen einer Mitteilung tragen bis zu zwei Aktionen `rival-react:<Mitteilung>:<Vorlage>` (Text in der Fassung der empfangenden Person) und „Mehr …“ (`/rivals?event=<id>`, öffnet das Reaktionsblatt); mit „Details verbergen“ keine Aktionen. Der Service Worker schreibt eine gewählte Reaktion wie `LocalStore.write` in dieselbe IndexedDB-Transaktion aus Stand und Operation und überträgt die Warteschlange sofort (`backgroundSync`, Sitzungscookie und CSRF-Token). Abweichend von docs/02 §3.8a („direkt an die API“) geht er damit über die Warteschlange statt über `PUT`: dieselbe Idempotenz, dieselbe Grenze und offline ohne zweiten Weg. Ist die App offen, überlässt er ihr den Abgleich und meldet die neue Reaktion (`RIVAL_REACTION_CHANGED`).

### Zustellung der Reaktion

- Der Zustellstatus steht an der Reaktion selbst (`status`, `claimed_at`, `sent_at`) statt in `rival_delivery`: Es gibt genau eine empfangende Person, und ein Ändern ersetzt die Zeile. Prüfung wie bei Mitteilungen (`RivalDispatcher.reactionStatus`): Empfänger nicht aktiv → `overview`, reagierende Person stummgeschaltet → `muted`, Ruhezeit → `quiet`, sonst `pending`. Gesendet wird nach dem Commit (`sendReactionNow`), Nachzügler über den Lauf mit `SKIP LOCKED`; nur die aktuelle Version wird als gesendet markiert.
- Push `RIVAL_REACTION` ohne Aktionen, Titel Name der reagierenden Person, Text „reagiert: 👏 Respekt!“ in der Sprache der Empfängerin, Tag und Topic je reagierender Person (`gp-rival-<id>`), damit eine geänderte Reaktion die vorige ersetzt. Ziel `/rivals?reaction=<id>`.
- Während des Trainings (App sichtbar und fokussiert unter `/workout`) zeigt der Service Worker keine Systembenachrichtigung, sondern schickt `RIVAL_REACTION` an die App; sie zeigt einen kurzen Toast oben (`ToastService.show(…, { placement: 'top' })`), ohne Ton und ohne die Erfassung zu verdecken.

### Verlauf, Export, Löschung

- Bis zur Übersicht (#120) zeigt `/rivals` je Mitteilung „Reagieren“ und „Deine Reaktion: …“ (lokaler Stand vor dem des Servers) sowie empfangene Reaktionen als eigene Einträge.
- Abweichung von docs/02 §3.6 („Liste, Verlauf und Reaktionsvorlagen werden gespiegelt“): Vorlagen lassen sich nicht roh spiegeln, weil der Client sonst alle drei Fassungen hätte und die passende nur über das Geschlecht wählen könnte. Gespiegelt wird deshalb die fertige Auswahl je Mitteilung: Der Client legt jede geladene Antwort von `reaction-options` im Lese-Cache ab (90 Tage wie die Mitteilungen) und hält ihren Stand `chosen` beim Wählen und Zurücknehmen nach; offline und nach einem Neustart wählt das Blatt daraus. Nur für eine Mitteilung, deren Blatt noch nie online offen war, erklärt es offline, dass die Auswahl mit Netz lädt. Der gespiegelte Verlauf kommt mit der Übersicht (#120); sie soll die Auswahl je Mitteilung mitliefern, damit auch das entfällt.
- Eine hier zurückgenommene Reaktion gilt im Blatt und im Verlauf vor dem zuletzt geladenen Stand des Servers, bis der Verlauf neu lädt.
- Export: eigene Reaktionen im Abschnitt `rival.rivalReaction` (Anlass, Zeitpunkt, Emoji, Texte). Widerruf löscht eigene Reaktionen und alle Reaktionen auf eigene Mitteilungen (meldet die Löschung den Geräten der Reagierenden), Kontolöschung ebenso; Reaktionen hängen mit `ON DELETE CASCADE` an ihrer Mitteilung und verfallen mit ihr nach 90 Tagen.

## Folgen

- Neue Vorlagen brauchen alle sechs Texte; der Seed prüft das über `NOT NULL`.
- Die Kopie der Texte kostet etwas Speicher je Reaktion, erspart aber jede Rückfrage beim Profil beim Lesen und hält FR-35 ohne Sonderfälle ein.
- Screenshots der Systembenachrichtigung lassen sich im E2E-Test nicht aufnehmen (Playwright zeigt keine Benachrichtigungen); die Aktionen prüfen `RivalReactionIT` (Nutzlast) und `tools/sw.test.mjs` (Service Worker).
