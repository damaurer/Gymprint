# Wiederherstellung von Gymprint

Runbook für die Wiederherstellung der Datenbank (#125, ADR 0098, docs/03 B7). Zielwerte: Datenverlust höchstens 15 Minuten (RPO), Wiederanlauf innerhalb von 4 Stunden (RTO). Alle Befehle auf dem Server unter `/opt/gymprint` als Benutzer `gymprint`, sofern nicht anders angegeben. Die Proben nach diesem Runbook stehen in [`docs/betrieb/wiederherstellungsproben.md`](../../docs/betrieb/wiederherstellungsproben.md).

Zwei Szenarien:

- **A. Server verloren** (Hardware, Rechenzentrum, Verschlüsselung durch Angreifer): neuer Server, Wiederherstellung aus **repo2** bis zum letzten archivierten WAL.
- **B. Fehlerhaftes Release** (Migration zerstört Daten, falsche Massenänderung): gleicher Server, Wiederherstellung aus **repo1** auf den Wiederherstellungspunkt `release-<digest>` vor dem Ausrollen oder auf einen Zeitpunkt.

Unabhängig vom Szenario gilt danach immer Abschnitt **C. Nach der Wiederherstellung**.

## Vorher

1. Entscheiden und festhalten (Uhrzeit, wer, warum). Bei Szenario B: Ist ein Zurückspielen nötig, oder reicht `bin/gymprint-deploy rollback`? Ein Rücksprung des Images allein macht keine Migration rückgängig.
2. Gymprint anhalten, damit keine neuen Daten entstehen: `docker compose stop gymprint caddy`. Die Wartungsseite liefert Caddy dann nicht mehr; Geräte arbeiten offline weiter und senden später.
3. Ziel bestimmen:
   - Szenario A: letzter archivierter Stand, kein Ziel nötig.
   - Szenario B: Wiederherstellungspunkt aus `state/history.log` (`release-` plus die ersten 12 Zeichen des Digests, der **vor** dem fehlerhaften Release lief, wird beim Ausrollen des fehlerhaften gesetzt) oder ein Zeitpunkt in UTC kurz vor dem Fehler.
   - Vorhandene Sicherungen: `docker compose exec postgresql pgbackrest --stanza=gymprint info`.

## A. Server verloren (repo2)

1. Neuen Server nach [`docs/betrieb/produktion.md`](../../docs/betrieb/produktion.md) bis einschließlich der Geheimnisse einrichten. Die Schlüssel der Datensicherung (`GYMPRINT_BACKUP_CIPHER_PASS`, `GYMPRINT_BACKUP_REPO2_CIPHER_PASS`, `GYMPRINT_BACKUP_S3_KEY`, `GYMPRINT_BACKUP_S3_KEY_SECRET`) und alle übrigen Geheimnisse kommen aus dem Geheimnisspeicher der Betreiber (versioniert, auch die VAPID-Schlüssel). Ohne den Schlüssel von repo2 ist die Sicherung nicht lesbar.
2. `.env` mit demselben `GYMPRINT_DB_IMAGE` und denselben `GYMPRINT_BACKUP_S3_*` wie zuvor; Firewall-Regel für das Netz `backup` (produktion.md).
3. Leeres Datenbank-Volume anlegen und zurückspielen (PostgreSQL läuft dabei nicht):

   ```bash
   docker compose create postgresql
   docker compose run --rm --no-deps postgresql bash -c \
     'mkdir -p "$PGDATA" && chmod 700 "$PGDATA" && pgbackrest --stanza=gymprint --repo=2 --type=default --target-action=promote restore'
   ```

   `--type=default` spielt alle archivierten WAL-Dateien nach. Dauer notieren.
4. PostgreSQL starten und abwarten, bis die Wiederherstellung abgeschlossen ist: `docker compose up -d postgresql`, dann `docker compose exec postgresql psql -U gymprint -d gymprint -c 'select pg_is_in_recovery()'` bis `f`.
5. Stanza prüfen und sofort eine neue Vollsicherung anlegen (repo1 ist auf dem neuen Server leer): `bin/gymprint-backup stanza`, dann `bin/gymprint-backup full`.
6. Weiter mit **C**.

## B. Fehlerhaftes Release (repo1, Punkt oder Zeitpunkt)

1. Das Image, das **vor** dem Fehler lief, wieder eintragen, ohne zu starten: `bin/gymprint-deploy status` zeigt es; nach der Wiederherstellung mit `bin/gymprint-deploy deploy <digest>` ausrollen (Schritt C.4). Sonst wendet das fehlerhafte Release seine Migration erneut an.
2. PostgreSQL anhalten: `docker compose stop postgresql`.
3. Zurückspielen mit `--delta` (nur geänderte Dateien, schneller):

   ```bash
   # auf den Wiederherstellungspunkt vor dem Ausrollen
   docker compose run --rm --no-deps postgresql pgbackrest --stanza=gymprint --repo=1 --delta \
     --type=name --target=release-<12 Zeichen> --target-action=promote restore
   # oder auf einen Zeitpunkt (UTC)
   docker compose run --rm --no-deps postgresql pgbackrest --stanza=gymprint --repo=1 --delta \
     --type=time --target='2026-12-02 14:05:00+00' --target-action=promote restore
   ```

4. `docker compose up -d postgresql`, warten bis `pg_is_in_recovery()` = `f` (wie A.4).
5. Nach dem Zurückspielen beginnt PostgreSQL eine neue Zeitlinie. Sofort `bin/gymprint-backup full`; ältere Sicherungen bleiben bis zum Ablauf der Frist nutzbar.
6. Weiter mit **C**.

## C. Nach der Wiederherstellung

Gymprint darf erst starten, wenn die Wiederherstellung festgehalten ist:

1. `bin/gymprint-backup post-restore <ziel>` mit dem Ziel aus „Vorher“ (z. B. `repo2-latest` oder `release-0123abcd4567`). Das legt eine Zeile in `restore_event` an:
   - **Neue Sync-Epoche:** Geräte senden ihre Warteschlange, senden abgeschlossene Einheiten der letzten 24 Stunden und ein laufendes Training erneut (der Server hängt nur an, was fehlt) und laden danach alles neu. Einheiten, die nach dem Ziel abgeschlossen wurden, kommen so von den Geräten zurück; was nur auf dem Server entstand (z. B. Vorschläge des Trainers, Gym-Änderungen anderer), ist verloren.
   - **Keine alten Benachrichtigungen:** Erinnerungen holen nichts nach, Kontrahenten-Mitteilungen und Reaktionen von vor dem Zeitpunkt gehen nur in die Übersicht, Erinnerungen an Vorschläge werden übersprungen.
   - **Abgleich mit Keycloak als Probelauf.**
2. Gymprint starten: `bin/gymprint-deploy deploy <digest des passenden Images>`. Die Sicherung vor dem Ausrollen läuft dabei schon gegen die wiederhergestellte Datenbank.
3. Abgleich prüfen, nach spätestens 5 Minuten: `bin/gymprint-backup reconcile`.
   - `dry_run` mit Anzahl: So viele Profile haben kein Keycloak-Konto mehr (Konten, die nach dem Ziel gelöscht wurden). Plausibel? Dann `bin/gymprint-backup reconcile --apply --allow <Anzahl>`; der nächste Lauf löscht genau diese Daten erneut.
   - `review`: mehr als erlaubt (ohne Freigabe 10). Nicht einfach freigeben: Realm und Keycloak-Adresse prüfen (zeigt Gymprint auf den richtigen Realm?), dann mit passender Zahl freigeben.
   - `keycloak_incomplete`: Keycloak lieferte keine vollständige Liste; es wurde nichts gelöscht, der nächste Lauf versucht es erneut. Keycloak und den Service-Account `gymprint-admin-client` prüfen.
   - `done`: erledigt.
4. Von außen prüfen: `bin/gymprint-smoke https://<domain>`; Dashboard „Überblick“, Alarme der Datensicherung (B10a).
5. Wenn nötig: Personen informieren, deren Daten nach dem Ziel auf dem Server entstanden und nicht von einem Gerät zurückkamen (Datenschutz, docs/03 B8).
6. Protokoll in docs/betrieb/wiederherstellungsproben.md (auch für echte Wiederherstellungen): Szenario, Ziel, Dauer je Schritt, Ergebnis des Abgleichs, Auffälligkeiten.

## Keycloak

Der Realm ist Code (`keycloak/realm/gymprint.yaml`, ADR 0015); bei Verlust von Keycloak den Realm mit keycloak-config-cli neu anlegen ([`docs/betrieb/keycloak.md`](../../docs/betrieb/keycloak.md)). Benutzer und Passwörter liegen in der Datenbank von Keycloak und brauchen deren eigene Sicherung; der wöchentliche Realm-Export (`backups/realm/`) enthält keine Benutzer. Wurde Keycloak aus einer älteren Sicherung zurückgespielt als Gymprint, findet der Abgleich in C.3 Profile, deren Konto in Keycloak fehlt: dann **nicht** freigeben, sondern zuerst Keycloak klären.
