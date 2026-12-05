# ADR 0098: Datensicherung, Wiederherstellung und Aufbewahrung

- Status: angenommen
- Datum: 02.12.2026
- Aufgabe: #125 (Schritt 102 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: TNFA-05, TNFA-15 · NFA-05 · FR-02 (Einheiten nur anhängen)
- Bezug: docs/03 B4, B5, B6, B7, B8, B10a · ops/backup/RESTORE.md · docs/betrieb/wiederherstellungsproben.md · ADR 0021 (geplante Aufgaben) · ADR 0023 und ADR 0025 (Synchronisation) · ADR 0028, ADR 0096 (Betrieb, Härtung) · ADR 0097 (Überwachung)

## Kontext

Bis #124 sicherte `bin/gymprint-deploy backup` die Datenbank einmal nachts mit `pg_dump` auf denselben Server. Damit waren die Zusagen aus docs/03 B7 (RPO 15 Minuten, RTO 4 Stunden, zweiter Standort in Deutschland, verschlüsselt, 30 Tage) nicht zu halten. Außerdem fehlte, was nach einer Wiederherstellung passiert: Geräte kennen neuere Stände als der Server, Konten, die nach der Sicherung gelöscht wurden, tauchen wieder auf, und Benachrichtigungen, deren Versand die Sicherung nicht mehr kennt, gingen ein zweites Mal hinaus. Die Aufbewahrungsjobs (#98, #122, Outbox, Erinnerungen, Kopplung) hatten je eigene Zeitpläne, löschten ohne Stapelgrenze und meldeten nichts.

## Entscheidung

### pgBackRest im eigenen Datenbank-Image

- `ops/backup/postgres/Dockerfile`: dasselbe offizielle PostgreSQL-Image (Digest) plus pgBackRest aus PGDG in fester Version. pg_trgm und unaccent sind contrib des Basis-Images. Gebaut, mit Trivy geprüft und signiert wie das Image der Anwendung (`build.sh`, CI-Job `db-image`), ausgerollt nur per Digest (`GYMPRINT_DB_IMAGE`). `bin/gymprint-deploy` prüft auch diese Signatur.
- Der Einstiegspunkt schreibt die Konfiguration aus `secrets-backup/` in ein tmpfs und startet PostgreSQL mit `archive_mode=on`, `archive_command=pgbackrest archive-push` (asynchron mit Spool) und `archive_timeout=300`: Höchstens 5 Minuten Daten fehlen bei Totalverlust des Servers, deutlich unter dem RPO von 15 Minuten.
- **repo1** lokales Volume, **repo2** S3 in einem zweiten Rechenzentrum in Deutschland, beide `aes-256-cbc` mit eigenen Schlüsseln, Aufbewahrung zeitbasiert 30 Tage (`repo*-retention-full-type=time`). Vollsicherung täglich um 22:30 Uhr, getrennt von den Nachtläufen der Anwendung (Aufbewahrung 03:30 UTC, Programmprüfung, Erinnerungen); zuerst repo1, dann repo2.
- Schlüssel der Datensicherung liegen getrennt in `secrets-backup/` (`bin/gymprint-secret` legt `GYMPRINT_BACKUP_*` dort ab). Nur PostgreSQL hängt das Verzeichnis ein; Gymprint sieht sie nie. Die Schlüssel stehen zusätzlich versioniert im Geheimnisspeicher der Betreiber, sonst ist repo2 nach Verlust des Servers wertlos (B7).
- Für repo2 hängt PostgreSQL zusätzlich am Netz `backup` mit festen Adressen; die Firewall des Servers (`DOCKER-USER`) lässt aus diesem Netz nur den S3-Endpunkt zu. pgBackRest kann keinen HTTP-Proxy, deshalb nicht über `egress` (ADR 0096). `deploy/test/check.sh` lässt diese eine Ausnahme zu und prüft die festen Adressen.

### Sicherung vor jedem Ausrollen

`bin/gymprint-deploy` ruft vor dem Start `bin/gymprint-backup pre-deploy <digest>`: inkrementelle Sicherung in repo1 und `pg_create_restore_point('release-<digest>')`. Scheitert eins davon, bricht das Ausrollen ab, bevor etwas geändert ist. Damit lässt sich auf den Stand genau vor einer Migration zurückkehren (RESTORE.md, Szenario B).

### Nach einer Wiederherstellung

Eine Zeile in `restore_event`, angelegt von `bin/gymprint-backup post-restore` vor dem Start von Gymprint, steuert drei Dinge (`RestoreEventStore`):

1. **Neue Sync-Epoche:** Die ID der neuesten Wiederherstellung steht in jeder Seite der Änderungsfolge und in der Erstbefüllung (`epoch`). Ein Gerät mit anderer Epoche sendet seine Warteschlange, sendet abgeschlossene Einheiten der letzten 24 Stunden erneut als `CREATE` (der Server hängt nur an, was fehlt, FR-02), ebenso ein laufendes Training dieses Geräts (ein `CREATE` auf ein vorhandenes gilt als Änderung), und lädt neu (`sync-epoch.ts`). Denselben Weg nimmt es bei 410 `sync-changes-expired`.
2. **Sperre für alte Anlässe:** Erinnerungen holen nichts nach, Kontrahenten-Mitteilungen und Reaktionen von vor der Wiederherstellung gehen nur noch in die Übersicht, offene Erinnerungen an Vorschläge werden übersprungen. Ihre Zustellnachweise gingen mit der Wiederherstellung verloren; ein zweiter Versand wäre schlimmer als keiner.
3. **Abgleich der Profile mit Keycloak** (`RestoreReconciliation`, alle 5 Minuten für offene Wiederherstellungen): Profile ohne Keycloak-Konto wurden nach der Sicherung gelöscht und werden erneut über `AccountDeletionService` gelöscht. Standard ist der Probelauf (zählt nur). Liefert Keycloak keine vollständige Liste (Anzahl aus `/users/count`), wird nichts gelöscht. Mehr als 10 Treffer (`gymprint.restore.reconcile-limit`) stoppen den Abgleich; Freigabe von Hand mit `reconcile --apply --allow N`. Ein Fehler hier löscht echte Konten, deshalb lieber stoppen als raten.

### Änderungsfolge mit Frist

`sync_change` wächst ohne Grenze. Sie wird nach 90 Tagen gelöscht (`sync-changes`). Damit ein Gerät mit älterem Stand keine Löschungen verpasst, merkt sich `sync_change_floor` je Person und je gemeinsamem Bereich die höchste gelöschte Folge-Nummer (in derselben Anweisung wie das Löschen). Fragt ein Gerät mit `since` unter dieser Grenze, antwortet der Server 410 und das Gerät lädt neu. Eine globale Grenze hätte jedes Gerät, das ein paar Tage offline war, täglich neu laden lassen.

### Gemeinsame Aufbewahrung

- `RetentionPolicy` (Paket `app.gymprint.retention`): Name, Frist aus der Konfiguration, Takt (täglich oder stündlich) und eine Funktion `purge(before, now)`. Jedes Modul liefert seine Regeln als Beans; Stapel zu 1.000 Zeilen je Transaktion über einen Zeitindex (`ctid = any(array(… limit ?))`).
- `RetentionJob` führt alle Regeln aus (täglich 03:30 UTC, stündlich zur fünften Minute; ShedLock), protokolliert nur Name und Anzahl und schreibt `gymprint.retention.deleted`, `gymprint.retention.failures` und `gymprint.retention.last-success` je Regel (Alarm nach 48 Stunden ohne Erfolg). Der Zeitpunkt des letzten Erfolgs steht in `retention_run`, damit der Alarm einen Neustart übersteht.
- Übernommen: Agentenläufe und Kontingenttage (#98), Tageszähler (#103), Idempotenzschlüssel, Outbox, Erinnerungen, Kontrahenten (#122, Metrik `gymprint.rival.retention` bleibt), Kopplungstoken. Neu: Änderungsfolge, abgelaufene und zurückgezogene Einladungen. Die Tabelle in docs/03 B8 ist mit den registrierten Regeln abgeglichen (`RetentionPoliciesIT`); jede Regel hat dort einen Fall mit festem Stichtag (eine Zeile knapp davor geht, eine knapp danach bleibt).

### Proben

- **Wöchentlich automatisch** (`gymprint-backup probe`, `probe.compose.yaml`): neueste Sicherung aus repo2 in ein frisches Volume (`--type=immediate`), `pg_amcheck`, Zahl der Liquibase-Changesets gegen die laufende Datenbank, Gymprint gegen die Kopie starten (ohne geplante Aufgaben über `gymprint.scheduling.enabled=false`, in einem Netz ohne Verbindung nach außen: kein Push, keine E-Mail, kein KI-Anbieter), Bereitschaft abwarten, alles löschen. Ergebnis als Kennzahl, Alarm bei Fehlschlag oder nach 8 Tagen ohne Lauf.
- **Vierteljährlich von Hand** nach RESTORE.md auf der Testumgebung, beide Szenarien mit gemessener Dauer, Protokoll in docs/betrieb/wiederherstellungsproben.md.
- **Realm:** wöchentlicher Teilexport, verglichen mit `keycloak/realm/gymprint.yaml` (`gymprint-realm-drift`). Der Realm ist Code (ADR 0015); der Export sichert nur gegen Abweichungen in der Konsole.

### Überwachung

`bin/gymprint-backup metrics` schreibt alle 5 Minuten eine Datei für den Textfile-Collector von node_exporter (`gymprint_backup_*`: letzte Vollsicherung je Repository, WAL-Archivierung aus `pg_stat_archiver`, Prüfung, Probe, Belegung, Realm). postgres_exporter liefert `pg_stat_archiver` in der eingesetzten Version nicht verlässlich; so kommt alles aus einer Quelle. Alarme in docs/03 B6 und B10a, promtool-Tests wie ADR 0097; die Konsistenzprüfung kennt die Namen aus dem Skript.

## Alternativen

- **pg_dump nachts plus Kopie:** einfach, aber RPO 24 Stunden und keine Wiederherstellung auf einen Zeitpunkt. Verworfen.
- **WAL-G oder Barman:** gleichwertig für den Zweck. pgBackRest wegen Verschlüsselung je Repository, zeitbasierter Aufbewahrung, `verify` und asynchroner Archivierung in einem Werkzeug und weil es im PGDG-Repository des Basis-Images liegt.
- **repo2 über den ausgehenden Proxy:** pgBackRest unterstützt keinen HTTP-Proxy; ein eigener S3-Proxy wäre ein weiterer Dienst. Stattdessen eigenes Netz mit Firewall-Regel.
- **Abgleich der Konten ohne Grenze:** Fehlt Keycloak ein Teil der Benutzer (Ausfall, falscher Realm), würde der Abgleich echte Konten löschen. Deshalb Probelauf, Vollständigkeitsprüfung und Grenze.
- **Geräte bei neuer Epoche nur neu laden:** Einheiten, die nach der Sicherung abgeschlossen und schon bestätigt wurden, wären verloren. Das erneute Senden der letzten 24 Stunden deckt RPO und Zeit bis zur Wiederherstellung ab; ältere Einheiten liegen in der Sicherung.

## Folgen

- Neues Image `gymprint-postgres` im Lebenszyklus der Anwendung (Bau, Prüfung, Signatur, Digest in `.env`). Beim Umstieg einmal `bin/gymprint-backup stanza` und eine Vollsicherung (docs/betrieb/produktion.md).
- Der erste Bau des Images in der CI prüft die feste pgBackRest-Version; in der Cloud-Sandbox der Entwicklung sind die Debian- und PGDG-Spiegel gesperrt, das Image wurde dort nicht gebaut.
- Geräte laden nach einer Wiederherstellung einmal neu, auch wenn ihnen nichts fehlt.
- Vor jedem Ausrollen dauert die inkrementelle Sicherung einige Sekunden bis Minuten.
