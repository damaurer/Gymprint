# ADR 0117: Matrix-Modelle als eigene Modellliste ohne Gewichtsangaben

- Status: angenommen
- Datum: 06.12.2026
- Anforderungen: FA-HERST-02 · FA-HERST-08 · FR-19
- Bezug: ADR 0103 (Herstellerquellen) · ADR 0104 (Gerätekatalog) · ADR 0105 (Herstellerabfrage) · docs/hersteller/quellen.md

## Kontext

Maurer möchte alle Geräte von Matrix Fitness im Gerätekatalog haben. Eine Zusage von Matrix (Johnson Health Tech) liegt nicht vor; die Anfrage aus docs/hersteller/anfrage.md ist nicht verschickt. ADR 0103 lässt Herstellerdaten nur aus Quellen mit Erlaubnis zu, weil Web- und PDF-Kataloge als Datenbank geschützt sind (§ 87a ff. UrhG).

## Entscheidung

- Maurer hat am 06.12.2026 entschieden: Matrix kommt als **eigene Modellliste** in den Katalog. Sie enthält je Modell nur Modellname, Serie, Modellnummer und unsere eigene Zuordnung zum Gerätetyp. Gewichtsart, Gewichtsbereich, Schrittweite, Verstellpunkte und Übungen übernehmen wir nicht; die tragen Mitglieder am Gerät ein (FA-HERST-06).
- Grundlage sind die öffentlichen Produktübersichten auf matrixfitness.com (Stand 06.12.2026). Bilder, Texte und Datenblätter werden nicht übernommen.
- Die Liste liegt als CSV nach der Vorlage unter `docs/hersteller/matrix/matrix-produktliste.csv` und wird über den bestehenden Weg geladen: Datei-Quelle in der Administration (`/admin/manufacturer-sources`), Lizenzverweis `docs/hersteller/quellen.md#matrix-eigene-modellliste`, Probelauf, Aktivieren. Es gibt keinen neuen Code und kein neues Liquibase-Changeset; bestehende Datenbanken bleiben unberührt.
- Modelle ohne passenden Gerätetyp tragen einen beschreibenden Typtext. Der Abgleich hält sie zurück (`catalog_hold`) und legt Prüfpunkte `unknown-type` an. Die Administration entscheidet dort, ob ein neuer Gerätetyp nötig ist.
- Reine Ablagen (Hantel-, Scheiben-, Ball- und Mattenablagen, Wagen, Leerstationen) sind keine Trainingsgeräte und fehlen in der Liste.
- `MatrixProductListTest` prüft, dass die Datei der Vorlage entspricht, keine Gewichtsangaben enthält und jeder Typtext außer den bekannten offenen einen Gerätetyp genau trifft.

## Folgen

- Sagt Matrix später eine eigene Liste zu, ersetzt sie diese Quelle: neue Quelle anlegen, diese beenden (ADR 0106). Weil die Modellnummern als externe IDs dienen, ist ein Abgleich über die Artikelnummer möglich.
- Die Liste altert: Neue oder eingestellte Matrix-Modelle pflegt jemand von Hand in der CSV nach, dann neuer Upload mit Probelauf.
- Die Ausnahme gilt nur für Matrix. Für andere Hersteller bleibt ADR 0103 ohne Änderung.
