# ADR 0088: Kontrahenten-Modus – Modul, Profil, Einwilligung und Einstellungen

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #115, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-01, FA-RIVAL-02, FA-RIVAL-03, FA-RIVAL-05, FA-RIVAL-20, FA-RIVAL-23 · FA-SET-13 · NFA-14 · E-58, E-60, E-71
- Bezug: ADR 0023/0026 (Synchronisation, Einstellungen) · ADR 0064 (Web Push) · ADR 0078 (Fitnessprofil, `textVariant`)

## Kontext

Der Kontrahenten-Modus ist freiwillig, standardmäßig aus und beginnt mit einer eigenen Einwilligung (FA-RIVAL-02). Ausschalten pausiert nur, der Widerruf beendet alle Verbindungen und löscht die eigenen Mitteilungen auch bei den Kontrahenten (E-71). Das Modul muss streng vom Rest getrennt sein, vor allem vom KI-Trainer (FA-RIVAL-23), und ist die einzige Stelle, an der fremde Daten lesbar werden (Ausnahme von E-07 nach E-58). Verbindungen, Mitteilungen und Reaktionen folgen erst mit #117 bis #119; diese Aufgabe legt das Fundament.

## Entscheidung

### Server (Modul `rival`)

- `RivalProfile` (Tabelle `rival_profile`, 1:1 zum Profil, ID = Profil-ID): `active`, `consentVersion`/`consentedAt` (leer = keine Einwilligung), `shareValues` (Standard an), `quietFrom`/`quietTo` (Ortszeit `HH:mm`), `hideDetails`, `excludedAt`/`excludedReason`. Kein Name und kein Geschlecht: der Name kommt aus dem Konto (`UserProfileService`), die Form der Reaktionen nur über `ProfileService.textVariant` (NFA-14). Das Profil entsteht mit der ersten Einwilligung und bleibt nach dem Widerruf (ohne Einwilligung) bestehen, damit spätere Blockierungen erhalten bleiben; erst die Kontolöschung entfernt es.
- Fassung der Einwilligung als Konfigurationswert `gymprint.rival.consent-version` (`RivalProperties`), die Texte stehen im Client (`rivals.consent.*`, Konstante `RIVAL_CONSENT_VERSION`); beide steigen zusammen. Eine Einwilligung in einer älteren Fassung lässt den Modus ruhen (Zustand `outdated`), bis neu zugestimmt ist.
- `RivalAccessPolicy` ist die zentrale Regel: `status` (`none`, `outdated`, `excluded`, `paused`, `active`), `requireConsent` (403 `rival-consent-required`, 409 `rival-consent-outdated`, 403 `rival-excluded`), `requireActive` (zusätzlich 409 `rival-paused`), `isActive` für das Entstehen und Zustellen von Mitteilungen, `canRead`/`requireReadable` für fremde Daten (bis #117 nur die eigene Person, nicht lesbar = 404). Folgende Aufgaben prüfen jede Aktion hier.
- Online über `/api/rivals`: `GET /preview?language=` (echter Name, Beispielreaktion und Zeile zur Form als fertige Texte aus `i18n/rival*.properties`, nie das Geschlecht), `POST /consent` (Fassung und Schalter „Wert bei Bestleistungen mitteilen“; Modus an), `POST /consent/revoke` und `GET /api/rivals` (Zustand und Zahlen, verlangt die Einwilligung). Vorschau und Einwilligung gehen vor der Einwilligung, alles andere nicht.
- Einstellungen und Pausieren über die Warteschlange (`RivalProfileSyncHandler`, Entität `rival-profile`, „neuester gewinnt“ je Feld): nur `UPDATE`; ohne Profil 403. Ausschalten geht immer, jede andere Änderung nur mit gültiger Einwilligung ohne Ausschluss, Einschalten nur in der aktuellen Fassung. Einwilligung und Ausschluss stehen im Stand nur zum Lesen; Einwilligen und Widerruf setzen die Uhr von `active`, damit ein älteres „aus“ oder „an“ eines anderen Geräts nicht gewinnt.
- `RivalDataEraser` ist die Löschkaskade: `revokeConsent` (Verbindungen, eigene Mitteilungen und Reaktionen; Einwilligung gelöscht, Modus aus; Blockierungen bleiben) und `eraseAccount` (zusätzlich das Profil). Kontolöschung (`RivalDataContributor.deleteAll`) und die Datenschutzprüfung (#122) nutzen ihn; #117 bis #119 hängen ihre Tabellen in `eraseShared` ein.
- `RivalDataContributor` (Abschnitt `rival`, `UserDataOrder.RIVAL`): Export des Profils; der Import übernimmt nur die Einstellungen und nur ohne vorhandenes Profil, nie Einwilligung oder Modus.
- ArchUnit: `AI_DOES_NOT_ACCESS_RIVAL` (bestehend) und neu `RIVAL_INTERNALS_STAY_IN_RIVAL`: andere Module sehen nur `rival.service` (und künftige Ereignisse), nie Entitäten, Repositories oder Controller.

### Client

- `RivalService` (`core/rivals/rival.service.ts`, Regeln in `core/rivals/rival.ts`): Stand aus dem Spiegel `rival-profile` (lokale Schemaversion 22), `update` über `LocalStore.write`, `consent`/`revoke` online mit anschließendem Abgleich. Die Navigation zeigt „Kontrahenten“ nur bei eingeschaltetem Modus (`ShellStateService.rivalsEnabled`); sonst führt der Weg über die Einstellungen.
- Guards: `/rivals/...` nur mit gültiger Einwilligung ohne Ausschluss (`rivalConsentGuard`, sonst `/rivals/consent`, bei `connect` mit `?next=connect`), `/rivals/connect` zusätzlich nur eingeschaltet (`rivalActiveGuard`, sonst `/settings/rivals`).
- `/rivals/consent` (`RivalConsent`): drei Schritte mit Fortschrittspunkten nach den Artboards; erst „Zustimmen und einschalten“ schreibt. Danach die Erlaubnis für Benachrichtigungen über `PushService.enable` (angekündigt in Schritt 3), auf dem iPhone ohne Installation stattdessen der Installationshinweis; mit `next=connect` weiter zum Verbinden (#117).
- `/settings/rivals` (`RivalSettings`, Gruppe „Kontrahenten“ in den Einstellungen): Modus (ohne Einwilligung führt „an“ durch die drei Schritte), Werte, Details, Ruhezeit von–bis (Standard 22:00–07:00), Wege zu Kontrahenten und blockierten Personen mit Zahlen (online), „Einwilligung widerrufen“ als Sheet `RivalRevokeSheet` mit den Folgen und „Nur pausieren“; nur online.

## Begründung

- Ein Profil, das den Widerruf überdauert, trennt „keine Einwilligung“ sauber von „nie benutzt“ und hält Blockierungen, ohne eine zweite Tabelle für Vorlieben zu brauchen.
- Die Einwilligung online wie bei Gesundheitsangaben (ADR 0078): der Server muss die Fassung des gezeigten Texts prüfen. Der Widerruf online, weil er auch bei anderen Personen löscht und sofort wirken muss.
- Einstellungen offline über die Warteschlange folgen „Offline zuerst“; weil der Abgleich in Reihenfolge läuft, kommt ein Pausieren vor später erfassten Trainings beim Server an.

## Folgen

- Verbindungen (#117), Mitteilungen (#118), Reaktionen (#119), Blockieren (#120) und Ausschluss durch die Administration (#121) setzen auf `RivalAccessPolicy` und `RivalDataEraser` auf; `canRead` bekommt mit #117 die Verbindungen.
- Die Übersicht `/rivals` bleibt bis #118 ein Platzhalter; „Blockierte Personen“ zeigt bis #120 dorthin.
- Benutzerhandbuch 11.6 beschreibt Ausschalten noch als Widerruf; das korrigiert die Doku-Nacharbeit (#129, Klärung #23 Punkt 12).
