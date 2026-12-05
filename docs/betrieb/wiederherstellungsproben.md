# Wiederherstellungsproben

Protokoll der Proben nach [`ops/backup/RESTORE.md`](../../ops/backup/RESTORE.md) (#125, ADR 0098, docs/03 B7). Vierteljährlich von Hand auf der Testumgebung, beide Szenarien; zusätzlich läuft wöchentlich die automatische Probe (`bin/gymprint-backup probe`, Alarm RestoreProbeFailed). Echte Wiederherstellungen werden hier ebenso eingetragen.

## Vorgehen bei der vierteljährlichen Probe

1. Auf der Testumgebung Testdaten erzeugen: zwei Personen, je eine abgeschlossene Einheit, eine Person löscht danach ihr Konto. Uhrzeiten notieren.
2. Szenario B: Release ausrollen (Wiederherstellungspunkt entsteht), danach eine Änderung, dann nach RESTORE.md B auf den Punkt zurück; C vollständig, Abgleich soll genau ein Profil im Probelauf finden.
3. Szenario A: Server-Volume `postgresql-data` und `pgbackrest-repo` löschen (`docker compose down -v` nur auf der Testumgebung), nach RESTORE.md A aus repo2.
4. Prüfen: Einheit, die nach dem Ziel abgeschlossen wurde, kommt vom Gerät zurück; keine doppelten Erinnerungen; gelöschtes Konto bleibt gelöscht.
5. Eintrag unten mit gemessener Dauer je Schritt. Liegt die Summe über 4 Stunden (RTO) oder der Datenverlust über 15 Minuten (RPO), Maßnahme als Issue anlegen.

## Protokoll

| Datum | Umgebung | Szenario | Ziel | Zurückspielen | Bis bereit | Abgleich | Ergebnis | Durchgeführt von |
|---|---|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — | Noch keine Probe: Die erste vierteljährliche Probe folgt nach Einrichtung von repo2 auf staging (#125). | — |
