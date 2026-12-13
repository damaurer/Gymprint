# ADR 0109: Trainingsgeräte per Foto erkennen

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #253 (nachträglich ergänzt, nicht im Fahrplan #2), Epic Ausbaustufe 2 (#21)
- Anforderungen: FA-GYM-34 (neu) · FR-11 · TNFA-05 · TNFA-14 · E-31 · E-40
- Bezug: ADR 0069 (KI-Grundlagen) · ADR 0070 (Anonymisierung) · ADR 0086 (Befehlsauswertung als schlanker Endpunkt) · ADR 0104 (Gerätekatalog) · ADR 0105 (Herstellerabfrage) · ADR 0107 (Gym bestücken, Typmodelle) · ADR 0108 (Claude)

## Kontext

Wer im Studio ein Gerät erfasst oder im Training wissen will, was an einem Gerät geht, muss bisher den Namen kennen und suchen. Claude (#252) versteht Bilder. #253 verlangt: Foto aufnehmen, bis zu drei Gerätetypen als Kandidaten, daraus die Übungen über die globale Zuordnung (#132), Bestätigung vor jedem Speichern, keine Metadaten, nichts gespeichert, nichts in Logs, kein Aufruf ohne KI oder offline. Bisher sperrte die Anonymisierung jede Nachricht mit Medien (docs/02 §3.7.16).

## Entscheidung

### Eigener Zweck und schlanker Endpunkt

- Neuer Zweck `equipment_photo` (`AiPurpose.EQUIPMENT_PHOTO`, Aufgabe `AiTask.EQUIPMENT_PHOTO`) mit eigener Konfiguration in der Administration (Vorgabe Claude Haiku 5.5 bzw. Mistral Small, beide mit Bildeingabe). Haiku läuft wie die Sprachbefehle ohne Denken und mit der Denktiefe `voice-effort`. Der Name hat 15 Zeichen, weil `ai_model_config.purpose` 20 Zeichen fasst.
- `POST /api/ai/equipment-photo` mit dem Bild als Körper (`image/jpeg` oder `image/png`, höchstens 3 MB), kein Agentenlauf, keine Werkzeuge, kein Kontingent, eigene Ratenbegrenzung `equipment-photo` (20 je Tag und Person). Antwort: `candidates` mit `deviceTypeId`, `typeModelId`, `confidence`, optional `manufacturer`/`model` (gelesener Text), `features` und `catalogModel`.
- `AiGateway.client` prüft vor allem anderen KI-Schalter der Person, globalen Schalter und Konfiguration; erst danach fasst der Server das Bild an. Ohne KI geht nichts hinaus (WireMock zählt null Aufrufe).

### Bilder in der Anonymisierung

- Bilder sind ein neuer Inhaltstyp neben Text. Nur `AiRun.image(bytes)` meldet ein Bild an: nur für `EQUIPMENT_PHOTO`, nur JPEG, höchstens eines je Lauf. `AnonymizationAdvisor` lässt Medien nur durch, wenn der Lauf genau diese Bytes angemeldet hat (Identität, nicht Inhalt); Ton und fremde Bilder sperren die Anfrage wie bisher (`not_anonymized`). Text neben dem Bild läuft durch `scrub`. Gesendete Fassungen für Debug und Verbindungstest enthalten nur den Vermerk `[Bild image/jpeg]`.
- Doppelte Bereinigung: Der Client verkleinert auf 1.024 px lange Kante und kodiert über ein Canvas neu (`createImageBitmap` mit `imageOrientation: from-image`, `toBlob('image/jpeg', 0.85)`), dabei fallen EXIF, GPS und Gerätekennung weg. Der Server verlässt sich nicht darauf: `EquipmentPhotoImage` prüft Format (JPEG, PNG) und Abmessungen vor dem Dekodieren (höchstens 8.192 px und 40 Mio. Pixel), verkleinert und kodiert als JPEG ohne Metadaten neu. Nur dieses Ergebnis geht hinaus.
- Mit dem Bild gehen nur die Liste der aktiven Gerätetypen (ID, englischer Name, Synonyme; im Systemtext, damit der Anbieter ihn zwischenspeichert) und die Sprache der Merkmale. Keine Angaben zu Person, Gym oder Ort.
- Das Bild lebt nur im Speicher der Anfrage. Keine Tabelle, kein Spiegel, keine Warteschlange; Bild und Antwort erscheinen in keinem Log (Kennzahlen `gymprint.ai.equipment_photo` und `…candidates` nur mit Ausgang bzw. Anzahl).

### Nichts raten

- Strukturierte Ausgabe mit den Typ-IDs als Aufzählung; trotzdem prüft `EquipmentPhotoPrompt.parse`: unbekannte und doppelte IDs fallen weg, Sicherheit auf 0 bis 1, Texte gekürzt und ohne Steuerzeichen, höchstens drei, nach Sicherheit sortiert.
- Hersteller und Modell gleicht `EquipmentCatalogService.matchModel` gegen den Katalog ab: Hersteller über Name oder Alias, Modell über Name oder Modelltext, jeweils als ganzer Text nach `GymSearchText`; ein Modell mit anderem Gerätetyp passt nicht. Ohne eindeutigen Treffer bleibt es beim Gerätetyp.

### Bestätigung über die bestehenden Wege

- Im Blatt „Gerät hinzufügen“ öffnet „Per Foto erkennen“ den Baustein `gp-equipment-photo`: Hinweis (keine Personen, Gesichter, Namensschilder), dann „Foto aufnehmen“ (Dateifeld mit `capture="environment"`, die Kamera öffnet das System erst nach Antippen) oder „Aus Galerie wählen“. Kandidaten erscheinen als Karten mit Stufe (wahrscheinlich ab 0,7, möglich ab 0,4, sonst unsicher), Merkmalen, Katalogmodell und den Übungen des Typs. Die Wahl führt in denselben Schritt wie die Suche (Anzahl, Bereich, „Speichern“) und übernimmt über `EquipmentStore.adopt` das Katalogmodell oder das Typmodell (`TypeModels.modelId`). Ohne „Speichern“ wird nichts angelegt.
- Im Training bietet „Übung ersetzen“ „An diesem Gerät (Foto)“; `EquipmentPhotoSheet` zeigt je Kandidat die Übungen des Typs (ohne die schon im Training) und gibt die gewählte zurück, ersetzt wird wie bisher über `substituteExercise`.
- Die Schaltfläche erscheint nur mit „KI-Trainer verwenden“ und ist offline deaktiviert (`gpOnlineOnly`); die Suche von Hand bleibt immer.

### Qualität

`EquipmentPhotoBenchmarkIT` läuft nur lokal mit echtem Schlüssel über einen Ordner eigener Fotos (`erwartung.csv`) und meldet nur Zahlen; Abnahme ist der richtige Typ unter den ersten drei in mindestens 80 %. CI und Regressionstests nutzen `ReplayChatModel` mit `ai/replay/0114-equipment-photo.json`; Aufzeichnungen mit Bild passen über die Abmessungen des gesendeten Bildes (`image`), nie über seinen Inhalt.

## Folgen

- Der Prüfsatz von etwa 100 Fotos fehlt noch; Schwellen der Stufen werden daran nachgeschärft.
- Gesichter werden im Client nicht unkenntlich gemacht: Eine Bibliothek zur Gesichtserkennung wäre groß und würde das Leistungsbudget belasten; der Hinweis vor der Aufnahme und das Weglassen aller Metadaten tragen. Neu bewerten, wenn der Prüfsatz Personen auf Fotos zeigt.
- Die Datenschutzhinweise nennen Fotos als neue Datenart, die an den KI-Anbieter geht.

## Nachtrag 06.12.2026: Erkennung robuster

Ein Foto eines Kombigeräts (Butterfly und Reverse Butterfly) ergab mit Haiku 5.5 wiederholt „Kein bekanntes Gerät erkannt“, obwohl der Typ im Katalog steht. Geändert:

- Prompt: Bei erkennbarem Trainingsgerät nennt das Modell immer den nächstliegenden Typ, notfalls mit geringer Sicherheit; eine leere Liste nur ohne Trainingsgerät. Hauptgerät ist das Gerät im Vordergrund, Kombigeräte haben eigene Typen (Einzeltypen als Alternativen), Hersteller nur vom Hauptgerät.
- Schema: Vor den Kandidaten steht `observation`, eine kurze Beschreibung des Geräts (Haltung, Polster, Griffe, Bewegung, Gewichtsart, lesbare Marke). Ohne Denken ist das der einzige Platz zum Abwägen, bevor sich das Modell auf eine ID festlegt. Gymprint liest sie nicht, gibt sie nicht zurück und protokolliert sie nicht. Ausgabegrenze 800 statt 600 Tokens.
- Client: Liefert der Server einen Typ, den der Spiegel des Gerätekatalogs noch nicht kennt, lädt `gp-equipment-photo` den Spiegel einmal nach, statt den Kandidaten still wegzulassen.

## Nachtrag 11.12.2026: mehrere Geräte und Fotos, Animation

Wunsch von Maurer: mehrere Geräte je Foto erkennen, mehrere Fotos auf einmal wählen, während der Erkennung eine Animation.

- Antwort je Foto: `devices` (höchstens sechs, das auffälligste zuerst) mit `position` (kurze Lage im Bild in der Sprache der Person) und `candidates` wie bisher; im Schema je Gerät erst `observation`, dann `position`, dann `candidates`. Geräte ohne gültigen Kandidaten fallen weg. Ausgabegrenze 2.000 Tokens. Kennzahl `gymprint.ai.equipment_photo.devices` (Zahl der Geräte) ersetzt `…candidates`.
- Mehrere Fotos: Der Client schickt bis zu fünf Fotos nacheinander je als eigene Anfrage. So bleibt es bei einem Bild je Lauf in der Anonymisierung, jedes Foto zählt zur Ratenbegrenzung; die Grenze steigt dafür von 20 auf 100 Fotos je Tag und Person (Entscheidung Maurer 11.12.2026). Fällt ein Foto aus, gehen die übrigen weiter; Tagesgrenze und fehlende Verbindung beenden den Durchgang. Unter dem Ergebnis lassen sich weitere Fotos anhängen.
- Auswahl: je Gerät eine Gruppe mit den Kandidaten als Auswahl und „Nicht übernehmen“; ab „möglich“ ist der beste Kandidat vorausgewählt. Ein Gerät geht wie bisher in den Bestätigungsschritt, mehrere übernimmt „Gerät hinzufügen“ in einem Schritt mit Anzahl 1 und dem vorbelegten Bereich über `EquipmentStore.adoptAll` (offline über die Warteschlange); in der Abhakliste kommen sie abgehakt hinzu (`picked` trägt dafür `items`).
- Animation: Während der Erkennung zeigt der Baustein die gewählten Fotos als Vorschau (Objekt-URLs nur auf dem Gerät, danach freigegeben), über dem aktuellen läuft der Lichtstreifen `gp-scan` (`styles/_effects.scss`, Takt `--gp-motion-scan`), dazu „Foto 2 von 3 wird ausgewertet …“ als Live-Region. Bei reduzierter Bewegung bleibt nur der violette Rahmen.

## Nachtrag 12.12.2026: Geräte bebildert anzeigen

Wunsch von Maurer: Per Foto erfasste Geräte sollen in der Geräteliste nicht nur als Text erscheinen. Das Foto bleibt ungespeichert (Personen auf Gym-Fotos, Speicher, Moderation). Stattdessen zeigt jedes Gerät ein Bild seines Gerätetyps:

- 20 Symbole `device-*` im gemeinsamen Satz (`frontend/src/icons/`, ADR 0008), Zuordnung nur in `core/gyms/equipment-pictogram.ts` (`DEVICE_TYPE_PICTOGRAMS` je feinem Typ aus `docs/daten/geraetetypen.json`, Maschinen und Geräte ohne Typ über `KIND_PICTOGRAMS` je Art). Ein Test bricht, wenn ein neuer Gerätetyp außer Maschinen keinen Eintrag hat.
- Baustein `gp-equipment-pictogram` (dekorativ, Name steht daneben) in Geräteliste und Tabelle, auf „Gerät bearbeiten“ und bei den Kandidaten der Fotoerkennung. Er gilt für alle Geräte gleich, egal wie sie ins Gym kamen, und offline, weil das Symbol im Sprite liegt.
- Entscheidung Maurer (12.12.2026): nur Symbole, keine Fotoausschnitte, weder lokal noch für alle Mitglieder.

