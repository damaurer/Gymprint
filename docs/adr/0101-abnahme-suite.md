# ADR 0101: Abnahme-Suite mit Nachweis je Kriterium

- Status: angenommen
- Datum: 02.12.2026
- Aufgabe: #128 (Schritt 105 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: docs/01 §9 Abnahmekriterien 1 bis 11 und 14 bis 30 · docs/03 B5 (Modellwechsel)
- Bezug: docs/abnahme.md (Ergebnis) · ADR 0014 (E2E) · ADR 0069 bis 0071 (KI, Aufzeichnungen) · ADR 0028 (staging) · ADR 0100 (Studio-Test)

## Kontext

Die Kriterien aus docs/01 §9 sind über viele Aufgaben verteilt umgesetzt und dort einzeln getestet. Für den Start fehlte ein Nachweis je Kriterium aus Sicht der Person: ein durchgehender Ablauf mit Video, der sich gegen staging und genau das Image des Release-Kandidaten wiederholen lässt. Die KI-Kriterien sollen nächtlich ohne Kosten und deterministisch laufen und einmal gegen den echten Anbieter.

## Entscheidung

### Ein Playwright-Projekt, eine Datei je Kriterium

- `frontend/e2e/abnahme/` mit eigener Konfiguration (`pnpm abnahme`), eine Datei `ak-NN.spec.ts` je Kriterium. Die gemeinsamen Schritte (Person anlegen, zweites Gerät, Plan anlegen, Training, Mailpit, Standort, Programm, Kamera) liegen in `abnahme.ts`.
- Jeder Ablauf schreibt seine Belege als Anmerkung `nachweis` in den Bericht. Video, Trace und Screenshot entstehen immer, nicht nur bei Fehlern. Es gibt keine Wiederholungen, denn ein Nachweis gilt nur beim ersten Versuch.
- Gerät ist Pixel 7 mit deutscher Sprache und Zeitzone Europe/Berlin. Zwei Geräte derselben Person sind zwei Browserkontexte mit derselben Sitzung und getrennter Geräte-ID. Weitere Personen sind Wegwerfkonten über die Admin-API des Realms.
- Ergebnisse gehen nach `target/abnahme/` (HTML-Bericht, `ergebnis.json`, Videos). Den Status pflegt docs/abnahme.md von Hand mit Digest und prüfender Person.

### Zwei Betriebsarten für KI-Kriterien

- Die KI-Kriterien (3, 4, 8, 11, 16, 25, 28 und der KI-Teil von 26) tragen den Tag `@ki`. Die Option `kiModus` des Projekts entscheidet, wie sie laufen.
- **`abnahme`** (`kiModus: 'aufzeichnung'`): Die KI-Abläufe im Browser werden übersprungen. Ihre Anmerkungen nennen die Integrationstests, die dasselbe Kriterium mit `ReplayChatModel` und den Aufzeichnungen unter `ai/replay/` prüfen. Der Workflow `abnahme.yml` führt diese Tests nächtlich im Job „Abnahme KI (Aufzeichnungen)“ aus.
- **`abnahme-ki`** (`kiModus: 'anbieter'`, nur `@ki`): Dieselben Abläufe laufen im Browser gegen den in der Umgebung aktiven Anbieter. Geprüft wird deterministisch: Die Übung existiert in der Bibliothek, ist ausführbar und deckt die Muskelgruppen ab, die Gewichte sind gerundet, und es gibt keinen Gesundheitsbezug. Texte werden nicht verglichen. Das Projekt bleibt die Probe für Modell- und Anbieterwechsel (B5).
- Der Grund, warum der Browser im Aufzeichnungsmodus nicht gegen aufgezeichnete Antworten läuft: Die Aufzeichnungen des Servers hängen am anonymisierten Prompt (Platzhalter, vergröberte Daten) und passen nur zu den Testdaten der Integrationstests. Ein allgemeiner Stub (wie `tools/loadtest/stubs/ai-stub.mjs`) liefert zufällige Antworten und würde das Kriterium nicht belegen.
- Kriterium 24 (Anonymisierung am Stub) und die nur manuell prüfbaren Kriterien 5 und 17 haben eine Datei, die übersprungen wird und auf die Nachweise verweist. So hat jedes Kriterium seine Zeile im Bericht.

### Nächtlicher Lauf und staging

- `.github/workflows/abnahme.yml` läuft nachts und von Hand. Der Job „Abnahme (Browser)“ baut die App wie der E2E-Job, startet sie mit Profil `dev` und `GYMPRINT_INVITATION_MEMBER_QUOTA` und legt die Nachweise als Artefakt ab. Der Job „Abnahme KI (Aufzeichnungen)“ führt die Integrationstests aus. Der Job „Abnahme KI“ läuft nur von Hand gegen staging mit dem echten Anbieter.
- Gegen staging werden Adressen und Verwaltungskonto über `E2E_BASE_URL`, `E2E_KEYCLOAK_URL`, `E2E_KEYCLOAK_ADMIN`, `E2E_KEYCLOAK_ADMIN_PASSWORD` und `E2E_MAILPIT_URL` gesetzt.
- Kriterium 9, 10 und 21 legen Programm und Vorschlag über die Entwicklerendpunkte `/api/dev/program*` an. Die gibt es nur im Profil `dev`. Auf staging belegt sie der echte Ablauf im Lauf `abnahme-ki`.

## Folgen

- Jedes Kriterium hat genau eine Stelle im Bericht, auch wenn es manuell oder über Integrationstests belegt wird.
- Die nächtliche Suite kostet nichts und ist deterministisch. Ob ein neues Modell die Kriterien hält, zeigt nur `abnahme-ki`, und das ist Absicht.
- Die Abläufe sind lang (bis 3 Minuten je Kriterium) und laufen deshalb nicht bei jedem Pull Request.
- Manuelle Kriterien (2, 5, 14, 16, 17, 23, 29 auf realen Telefonen) bleiben Handarbeit mit Protokoll in docs/abnahme.md.
