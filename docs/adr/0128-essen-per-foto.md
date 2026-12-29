# ADR 0128: Essen per Foto mit Referenzwerten aus dem Internet

- Status: angenommen
- Datum: 29.12.2026
- Aufgabe: Wunsch Maurer vom 29.12.2026 (nicht im Fahrplan #2)
- Anforderungen: FA-NUTR-08 (neu) · FA-NUTR-02 · TNFA-05
- Bezug: ADR 0066 (Ernährung) · ADR 0070 (Anonymisierung) · ADR 0096 (ausgehender Proxy) · ADR 0109 (Geräte per Foto) · ADR 0110 (Kosten je Person) · ADR 0122 (Plan vom Foto)

## Kontext

Einträge in der Ernährung verlangen bisher Bezeichnung, Kalorien und Makronährstoffe von Hand. Die Erfassung soll auch per Foto gehen, und die Nährwerte sollen als Referenzwerte aus dem Internet kommen, passend zum erkannten Essen, statt vom Sprachmodell erfunden zu sein.

## Entscheidung

### Erkennen und Nachschlagen getrennt

- `POST /api/ai/food-photo` mit dem Bild als Körper, wie `plan-photo`: ein Modellaufruf ohne Agentenlauf, keine Speicherung, kein Kontingent, eigene Ratenbegrenzung `food-photo` (40 je Tag und Person). Neue Aufgabe `AiTask.FOOD_PHOTO` über den Zweck `chat`: Mengen schätzen und Gerichte zerlegen braucht das stärkere Modell. Kosten zählen als eigene Art `food_photo`, damit sie im Verbrauch sichtbar sind.
- Das Modell liefert je Lebensmittel (höchstens zwölf) Name, englischen Suchbegriff, Marke und Produkt einer Packung, Menge in g, die Nährwerttabelle, falls auf dem Foto lesbar, und eine Schätzung je 100 g. Die Schätzung ist der Rückfall und Plausibilitätsprüfung für die Treffer.
- Nach dem Modellaufruf sucht `FoodReferenceService` (Modul `nutrition`) die Werte. Kein zweiter Modellaufruf wählt aus: Treffer müssen mindestens die Hälfte der gesuchten Wörter enthalten und dürfen höchstens um den Faktor zwei von der Schätzung abweichen (unter 60 kcal Unterschied immer erlaubt); so fällt roher Reis weg, wenn gekochter auf dem Teller liegt. Bis zu vier Treffer gehen als Auswahl an den Client.

### Quellen

| Quelle | Wofür | Lizenz | Zugang |
|---|---|---|---|
| USDA FoodData Central (`/fdc/v1/foods/search`, Foundation, SR Legacy, Survey) | Grundlebensmittel und Gerichte | gemeinfrei (CC0), Quelle nennen | kostenloser Schlüssel, 1.000 Abfragen je Stunde |
| Open Food Facts (`/cgi/search.pl`) | verpackte Produkte mit lesbarer Marke | ODbL, Quelle nennen | ohne Schlüssel, 10 Suchen je Minute und Adresse |

- Reihenfolge: Nährwerttabelle auf dem Foto, Open Food Facts, USDA, Schätzung. Die App nennt die Quelle je Lebensmittel, verlinkt sie und kennzeichnet reine Schätzungen.
- Die USDA zählt Ballaststoffe zu den Kohlenhydraten; der Server zieht sie ab, damit die Werte zu Angaben in der EU passen.
- Hinaus geht nur der Suchbegriff, vom Server, ohne Bezug zur Person. Der USDA-Schlüssel (`GYMPRINT_FOOD_USDA_API_KEY`) steht im Geheimnisspeicher und reist im Kopf `X-Api-Key`; ohne ihn ist die Quelle aus. Das Profil `dev` nutzt den öffentlichen Probeschlüssel `DEMO_KEY` (30 je Stunde, 50 am Tag).
- Antworten bleiben einen Tag im Speicher, eine eigene Kopie der Datenbanken gibt es nicht. Open Food Facts begrenzt der Server selbst auf 8 Suchen je Minute. Fällt eine Quelle aus, bleibt die Schätzung.
- Verworfen: allgemeine Websuche (ADR 0075) mit Auswertung durch das Modell, weil Werte von beliebigen Seiten weder geprüft noch einheitlich je 100 g sind. Der Bundeslebensmittelschlüssel (BLS 4.0, seit Dezember 2025 kostenfrei) hat deutsche Bezeichnungen und Gerichte, aber wir haben keine Abfrageschnittstelle gefunden; er wäre als eingelesene Datei eine weitere `FoodSource`.

### Vorschau und Eintragen

- Auf `/nutrition` steht neben „Eintrag hinzufügen“ die Schaltfläche „Foto“ (nur mit „KI-Trainer verwenden“). Sie öffnet `FoodPhotoSheet` (nachgeladen): Foto aufnehmen oder wählen, dann je Lebensmittel Haken, Name, Menge, Auswahl der Werte und Quelle.
- „Eintragen“ legt je markiertem Lebensmittel einen Eintrag über `NutritionService.add` an (lokal und Warteschlange), die Menge steht im Namen („Reis (180 g)“). Es gibt keine neuen Felder am Eintrag, die Quelle wird nicht gespeichert.

## Folgen

- Mengen aus einem einzelnen Foto bleiben Schätzungen; die App bittet, sie zu prüfen.
- Bezeichnungen der USDA sind englisch, typisch deutsche Gerichte fehlen dort oft und fallen auf die Schätzung zurück.
- Geprüft ist gegen Aufzeichnungen und nachgestellte Quellen (`FoodPhotoIT`, `ai/replay/0128-food-photo.json`); ein Prüfsatz echter Essensfotos und ein Lauf gegen die echten Quellen fehlen noch.
