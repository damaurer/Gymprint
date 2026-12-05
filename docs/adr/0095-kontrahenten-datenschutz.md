# ADR 0095: Datenschutzpflichten und Prüfmatrix des Kontrahenten-Modus

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #122, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-02, FA-RIVAL-23, FA-RIVAL-24, NFA-14, TNFA-15, E-58, E-71 · docs/02 §3.8a (Aufbewahrung und Löschung, Abgrenzung zur KI) · docs/03 A9b.7, B8
- Bezug: ADR 0027 (Datenauskunft und Kontolöschung) · ADR 0088 (Zugriff, Löschkaskade) · ADR 0091 (Mitteilungen, `rival_delivery` 90 Tage) · ADR 0093 (Meldungen) · ADR 0094 (Administration)

## Kontext

Der Kontrahenten-Modus ist die einzige Stelle, an der Mitglieder Daten voneinander sehen (E-58). #115 bis #121 haben Einwilligung, Widerruf, Löschkaskade (`RivalDataEraser`), Export und die nächtliche Löschung nach 90 Tagen schon angelegt. Offen waren: die Frist von 7 Tagen für Zustellungen aus docs/02 §3.8a, die ADR 0091 bewusst nicht umgesetzt hatte, der Umgang mit Meldungen bei Kontolöschung (bisher verschwanden Meldungen über die gelöschte Person), und ein Nachweis, dass jede Rolle genau das sieht, was sie sehen darf.

## Entscheidung

### Aufbewahrung (`RivalEventJobs.purge`, ShedLock `rival-events-cleanup`; seit #125 Regeln `rival-events`, `rival-delivery-protocol` und `rival-reaction-sends` im gemeinsamen Lauf, ADR 0098)

- Nach `gymprint.rival.events.retention` (90 Tage) löscht der nächtliche Lauf Mitteilungen samt Bestleistungen, Zustellungen und Reaktionen (Kaskade), wie bisher.
- Neu nach `gymprint.rival.events.delivery-retention` (7 Tage): Das **Zustellprotokoll** einer Zustellung und einer Reaktion (Zustand `sent`, `quiet`, `muted`, `overview`, `failed`, Zeitpunkte `claimed_at`, `sent_at`) wird verworfen; die Zeile bleibt mit Zustand `archived` als Verlauf des Empfängers. Damit gilt die Frist aus docs/02 §3.8a für das, was ein Protokoll ist, ohne den Verlauf zu verlieren, der nach ADR 0091 an der Zustellung hängt. Eine Zustellung, die nach 7 Tagen noch aussteht, geht nicht mehr hinaus.
- Metrik `gymprint.rival.retention` mit `kind` `event`, `reaction`, `protocol`, `send`. Die stündliche Bereinigung der Kopplung (#116) bleibt unverändert.

### Kontolöschung (`RivalDataEraser.eraseAccount`)

- Wie bisher: Verbindungen, Blockierungen durch die Person und gegen sie, eigene Mitteilungen und Reaktionen (auch bei den Kontrahenten), Kopplungen, Nummer der Administration, Profil.
- Meldungen behalten ihr Ergebnis: `rival_report.reported_id` ist nullbar (`on delete set null`), offene Meldungen über die Person schließt die Löschung mit `closure = account_deleted` (ohne Ergebnistext), alle Meldungen über sie verlieren die Person. Eigene Meldungen bleiben ohne meldende Person für die Bearbeitung. Die Administration zeigt „Gelöschtes Konto“ ohne Nummer und bietet keinen Ausschluss an; der Export der meldenden Person enthält den Namen dann leer.

### Prüfmatrix

- `src/test/resources/rival-access-matrix.csv`: je Datum (Name, Startmitteilung, Bestleistung mit und ohne Wert, Reaktion, Zustand pausiert, Geschlecht) und Rolle (selbst, Kontrahent, stummgeschaltet, pausiert, beendet, blockiert, dritte Person, Administrator, Modul `ai`) `ja` oder `nein`.
- `RivalAccessMatrixIT` baut die Welt über die echten Wege (Ereignisse aus `workout`, Versand, Reaktionen, Beenden und Blockieren über die API) und prüft jede Zelle gegen alles, was die Rolle abrufen kann: Mitglieder alle Endpunkte des Modus und den Abgleich (`/api/sync/snapshot`, `/changes`), die Administration ihre Endpunkte, `ai` die Rohergebnisse der lesenden Werkzeuge im Lauf des verbundenen Kontrahenten. Ein Test prüft, dass jede Zelle genau einmal vorkommt, `RivalAccessMatrixDocTest`, dass docs/03 A9b.7 dieselbe Tabelle zeigt.
- `RivalPrivacyIT`: Fristen mit Metrik, Widerruf und Kontolöschung aus Sicht beider Seiten (Blockierungen bleiben beim Widerruf), Export (Namen der Kontrahenten, eigene Mitteilungen und Reaktionen, nichts von anderen), Push-Nutzlasten (nur bekannte Felder; mit „Details verbergen“ weder Name noch Anlass noch Übung noch Wert; nie Geschlecht, Gym, Dauer) und Protokolle (keine Namen, Inhalte, Notizen, Reaktionstexte, Token oder Codes).
- `AnonymizationIT.noRivalDataReachesTheAgent`: je Werkzeug ein Lauf über den falschen Anbieter; die aufgezeichneten Anfragen einer Person mit Kontrahenten, Mitteilungen und Reaktionen in beide Richtungen enthalten keine dieser Markierungen.

### Datenschutzhinweise

Der Abschnitt zum Modus (Zweck, Rechtsgrundlage, Daten, Empfänger, Fristen, Widerruf, Löschung, Auskunft) steht als Entwurf in docs/03 B8 und wird mit #129 veröffentlicht.

## Abweichungen

- docs/02 §3.8a nennt „RivalDelivery nach 7 Tagen löschen“: umgesetzt als Verwerfen des Zustellprotokolls nach 7 Tagen, die Zeile selbst lebt als Verlauf 90 Tage (Fortsetzung der Abweichung aus ADR 0091).
- Issue #122 nennt einen Prompt-Snapshot für die Abgrenzung zur KI: Der Systemprompt (`CoachPrompt`) enthält keine Personendaten und hat schon Snapshots; Personendaten erreichen den Agenten nur über Werkzeuge. Geprüft wird deshalb mit Markierungen in den aufgezeichneten Anfragen je Werkzeug statt eines Vergleichs ganzer Anfragen, die Lauf-IDs und Zeitangaben enthalten.
- Die Rolle „Modul `ai`“ der Matrix ist der Trainer des verbundenen Kontrahenten (fremde Daten); der Trainer der Person selbst ist über `AnonymizationIT` abgedeckt, weil dort eigene Angaben wie das Geschlecht im Fitnessprofil erlaubt sind.
- „Administrator“ umfasst die Administration des Modus und die Kennzahlen; die Benutzerverwaltung zeigt Kontonamen aus Keycloak und gehört nicht zum Modus.

## Folgen

- Neue Daten des Modus brauchen eine Zeile in der Matrix (CSV und docs/03 A9b.7) und eine Prüfung in `RivalAccessMatrixIT.sees`.
- Neue Tabellen mit Zuständen des Versands bekommen `archived` und hängen sich in `RivalEventJobs.purge` ein (seit #125: in `RivalRetention` als `RetentionPolicy`).
