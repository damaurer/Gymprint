# ADR 0020: Datenschutzhinweise und Einwilligung

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #45 (Schritt 22 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-AUTH-06 · FA-AUTH-07 · FA-SET-11 · FA-ADM-03 · NFA-05 · Abnahmekriterium 1 (Teil)
- Bezug: docs/02 §3.3 (ConsentRecord, PrivacyNoticeVersion), §3.4 (Konto, Admin), §4.3 (Guards) · docs/04 §5.2 · ADR 0018 (Datenvertrag) · ADR 0019 (Administration)

## Kontext

Vor der ersten Nutzung bestätigt jede Person die aktuellen Datenschutzhinweise. Gespeichert werden Version und Zeitpunkt, und bei einer neuen Version fragt die App erneut. Administratoren pflegen die Hinweise versioniert auf Deutsch und Englisch. Die Hinweise sind jederzeit einsehbar, auch offline. Ein Training darf dabei nie blockieren.

## Entscheidung

### Daten im Modul `account`

- **`PrivacyNoticeVersion`** (global): Nummer `notice_version` (eindeutig), `text_de` und `text_en` als Markdown, `valid_from`.
  - Ohne `valid_from` ist die Fassung ein Entwurf. Es gibt höchstens einen Entwurf (sonst 409 `error.privacy.draftExists`).
  - Aktiviert wird ein Entwurf mit dem Zeitpunkt der Aktivierung. Danach ist er unveränderlich (409 `error.privacy.noticeLocked`).
  - Aktuell ist die aktivierte Fassung mit der höchsten Nummer.
- **`ConsentRecord`** (`OwnedEntity`): Nummer der Fassung, `accepted`, `decided_at`.
  - Jede Bestätigung ist ein eigener Datensatz; der Verlauf bleibt erhalten.
  - `accepted` ist heute immer `true`: Wer ablehnt, meldet sich ab, und es entsteht kein Datensatz.
  - Der Fremdschlüssel auf `privacy_notice_version(notice_version)` verhindert Bestätigungen unbekannter Fassungen.
- Die Spalte heißt `notice_version`, weil `version` schon das optimistische Sperren aus `AbstractEntity` belegt.
- **Datenvertrag** (ADR 0018): `ConsentDataContributor` mit `UserDataOrder.CONSENT = 10`.
  - Export: der ganze Verlauf.
  - Import: Nichts wird übernommen. Eine Einwilligung gibt die Person selbst in dieser App, nie eine Datei.
- **Erstfassung** nach FA-AUTH-07 als Liquibase-Changeset in allen Umgebungen, sofort aktiv: Ohne aktive Fassung könnte niemand zustimmen. Die Texte liegen als Markdown unter `db/changelog/account/data/`. Die endgültige Fassung legt die Administration in #129 als Version 2 an.

### Endpunkte

- `GET /api/public/privacy-notice` (ohne Anmeldung): aktuelle Fassung mit beiden Sprachen.
  - Die App wählt die Sprache selbst und spiegelt beide.
  - Die Willkommensseite und Keycloak können später darauf verweisen.
- `GET /api/account/consent`: aktuelle und bestätigte Fassung, Zeitpunkt, `required`.
- `POST /api/account/consent` mit `{ noticeVersion }`: Nur die aktuelle Fassung zählt.
  - Eine abgelöste ergibt 409 `error.privacy.consentOutdated`, z. B. wenn während des Lesens eine neue aktiviert wurde.
  - Eine zweite Bestätigung derselben Fassung schreibt nichts.
- Administration unter `/api/admin/privacy-notices`, nur ROLE_ADMIN: Liste, Entwurf anlegen, ändern (mit `version` für optimistisches Sperren), aktivieren.
  - `AdminArea` `privacy`: Ein offener Entwurf zählt als offener Punkt.

### Durchsetzung auf dem Server

- `ConsentRequiredInterceptor` (Spring MVC, für `/api/**`): Ohne Bestätigung der aktuellen Fassung antwortet er mit 403 und dem neuen Problemtyp `/problems/consent-required` (`error.privacy.consentRequired`).
- Ein Interceptor statt eines Servlet-Filters, weil er nach Spring Security läuft, den `CurrentUserService` nutzt und seine Ausnahme wie jede andere über den `GlobalExceptionHandler` als Problem Details ausgibt.
- Ausgenommen sind:
  - `/api/account/**`: Dort wird die Einwilligung erteilt, und die App braucht Konto und Zeitzone schon vorher.
  - `/api/public/**`.
  - `/api/admin/**`: globale Daten, eigene Rolle. So kann eine Administratorin auch eine fehlerhafte Fassung korrigieren. In der Oberfläche liegt die Administration trotzdem hinter der Abfrage.
- **Kosten je Anfrage:**
  - Die aktuelle Nummer hält `PrivacyNoticeService` 30 Sekunden im Speicher. Nach einer Aktivierung auf demselben Knoten gilt sie sofort (der Speicher wird auch nach dem Commit geleert, damit eine gleichzeitige Anfrage nicht die alte Fassung festhält); Gymprint läuft als ein Knoten.
  - Die bestätigte Nummer merkt sich die Sitzung. Erst wenn beide nicht mehr übereinstimmen, fragt der Interceptor die Datenbank.

### Client

- **`consentGuard`** (`canMatch`) vor dem Rahmen und vor `/workout`, nach `signedInGuard`.
  - Mit `required` leitet er auf `/consent?returnUrl=…` um.
  - Ohne Verbindung (Status 0) oder bei gestörtem Server (5xx, z. B. während eines Deployments) lässt er durch, wie `signedInGuard`: Offline gilt die zuletzt bestätigte Fassung weiter, und die neue wird beim nächsten Start mit Verbindung abgefragt. Fachdaten schützt der Server ohnehin selbst.
  - Der Stand wird einmal je App-Start geladen.
- **`consentInterceptor`**: Ein 403 `consent-required` während der Nutzung, etwa nach einer Aktivierung, führt zur Abfrage und danach zurück. Nichts wird verworfen. Im aktiven Training (`/workout`) merkt er sich nur den Stand; gefragt wird beim Verlassen, wenn `consentGuard` den Rahmen prüft. Die Offline-Warteschlange (#50) wiederholt abgelehnte Aufrufe später.
- **Abfrage `/consent`** (docs/04 §5.2) ohne Rahmen:
  - vier Punkte und der Volltext im Sheet;
  - „Bestätigen & fortfahren“ erst nach dem Häkchen;
  - „Ablehnen“ meldet nach Rückfrage ab.
  - Das Ziel nach der Bestätigung muss ein Pfad dieser App sein.
- **Offline lesbar:** `PrivacyService` spiegelt die Hinweise in `localStorage` (`gp.privacyNotice`). `Einstellungen → Datenschutz → Datenschutzhinweise lesen` (`/settings/privacy`) zeigt ohne Verbindung den Spiegel mit Hinweis. Der Stand der Einwilligung bleibt nur im Speicher, weil er zur Person gehört.
- **Markdown ohne Bibliothek** (`shared/markdown`): ein kleiner Leser für Überschriften, Absätze, Listen, Trennlinien, fett, kursiv, Code und Links.
  - Das Ergebnis ist ein Baum, den `gp-markdown` über die Vorlage ausgibt, nie über `innerHTML`. HTML im Text bleibt deshalb sichtbarer Text, und die CSP bleibt unverändert.
  - Links nur mit `https:`, `http:` oder `mailto:`, mit `target="_blank"` und `rel="noopener noreferrer"`.
  - Eine Bibliothek wie `marked` bräuchte zusätzlich einen Sanitizer, also zwei neue Pakete (ADR 0002), für Funktionen, die die Hinweise nicht nutzen.
- **Administration** „Datenschutzhinweise“ nach dem Muster aus ADR 0019:
  - Fassungen in `gp-data-table` mit dem Status Entwurf, Aktuell oder Abgelöst.
  - „Neue Fassung“ legt einen Entwurf an, vorbelegt mit der aktuellen Fassung.
  - Ein Entwurf hat Textfelder für Deutsch und Englisch und eine Vorschau je Sprache.
  - Aktivieren nur nach dem Speichern und nach der Rückfrage „Alle müssen erneut zustimmen“.
- `FormatService.date(…, 'year')` für Datumsangaben mit Jahr, z. B. „20. November 2026“.

## Folgen

- Tests:
  - `ConsentIT`: erste Nutzung, Konflikt, neue Fassung in derselben Sitzung, öffentlicher Abruf, Erstfassung nach FA-AUTH-07.
  - `PrivacyNoticeAdminIT`: Rechte, Entwurf, Sperren, Aktivieren, unveränderlich.
  - Komponententests für Guard, Interceptor, Spiegel, Markdown, Abfrage, Einstellungen und Administration.
  - E2E: Die erste Anmeldung in `auth.setup.ts` und `auth.e2e.ts` läuft auf frischer Datenbank (CI) durch die echte Abfrage. `privacy.e2e.ts` prüft eine neue Fassung, die Rückkehr zum Ziel und das Lesen im Flugmodus.
- `AbstractRepositoryIT.newUser()` bestätigt die aktuelle Fassung, so wie nach Anmeldung und Abfrage. Für Tests ohne Bestätigung gibt es `newUserWithoutConsent()`.
- Neue Fachendpunkte brauchen nichts weiter: Der Interceptor gilt für alle Pfade unter `/api/**` außer den Ausnahmen.
- Die Einwilligung für Gesundheitsangaben (#105) und für den Kontrahenten-Modus (#115) sind eigene Einwilligungen mit eigenen Entitäten. Sie nutzen dieselbe Darstellung (`gp-markdown`).
- Keine neuen Pakete.
