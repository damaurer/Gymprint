# ADR 0115: Keine Geokodierung, Photon entfällt

- Status: angenommen
- Datum: 05.12.2026
- Aufgabe: Wunsch von Maurer vom 05.12.2026 („Entferne die Geokodierung und Photon“), außerhalb des Fahrplans
- Anforderungen: FA-GYM-25 (geändert) · E-23 (geändert) · FR-21 · TNFA-05
- Bezug: löst ADR 0054 (Geokodierung mit Photon) ab; ändert ADR 0055 (Gyms im Client), ADR 0061 (Stammdaten), ADR 0096 (Netze, `OutboundHttp`) · docs/01 FA-GYM-25 · docs/02 §1.1, §3.7.11 · docs/03 B1, B2, B4, B5, B6, B10 · Datenschutzhinweise §2 und §6, Verarbeitungsverzeichnis V6

## Kontext

Mit ADR 0054 lief ein eigener Photon-Container (OpenStreetMap-Daten für DACH) mit monatlichem Index-Wechsel, Stub für Entwicklung und Tests, Gesundheitskomponente, drei Alarmen und einem Hintergrundjob, der fehlende Koordinaten aus der Adresse nachtrug. Das ist viel Betrieb (zusätzlich 2 vCPU, 4 GB RAM, 20 GB SSD, Index-Pflege, ODbL-Hinweis) für eine Bequemlichkeit beim Anlegen eines Gyms. Maurer hat entschieden, die Geokodierung ganz zu entfernen.

Koordinaten eines Gyms braucht Gymprint weiterhin: „In der Nähe“ (Umkreisabfrage), die Dublettenprüfung nach Entfernung und die Gym-Erkennung (ADR 0059) arbeiten nur mit Gyms, die welche haben.

## Entscheidung

- **Adresse nur von Hand:** `GymNameOrt` und „Stammdaten ändern“ haben gewöhnliche Eingabefelder für Straße und Hausnummer, Postleitzahl und Ort. Kein Adressfeld mit Vorschlägen (`gp-address-field` entfällt), keine Rückwärtssuche.
- **Koordinaten nur vom Gerät:** „Meinen Standort verwenden“ beim Anlegen (und „Gym hier anlegen“ aus der Gym-Erkennung) übernimmt den Standort als Lage des Gyms, auf vier Nachkommastellen (etwa 10 m) gerundet, nur auf ausdrücklichen Wunsch der Person, die gerade im Gym ist. „Standort nicht verwenden“ nimmt ihn vor dem Anlegen wieder heraus. Das geht auch offline. Ohne Standort bleibt das Gym ohne Koordinaten; die Suche nach Name und Ort findet es, Umkreis und Erkennung nicht.
- **Stammdaten:** Eine geänderte Adresse ändert die Koordinaten nicht mehr.
- **Server:** `GeocodingService`, `PhotonClient`, `GeoCircuitBreaker`, `PhotonMonitor`, `GymGeocoding` (Nachtragen und Job `gym-geocoding`), `GeoResource` (`/api/geo/*`), `GeoProperties` (`gymprint.geo.*`), Ratenlimit `geo`, Problemtyp `geo-unavailable`, Metriken `gymprint.geo.*` und die Gesundheitskomponente `photon` entfallen. `GymDto` hat kein `coordinatesSource` mehr. `OutboundHttp.internal()` hatte nur Photon als Nutzer und entfällt; `external()` bleibt der einzige Weg für HTTP-Clients.
- **Schema:** `gym-0017-remove-geocoding` entfernt `coordinates_source`, `geocode_attempts`, `geocode_due_at`, den Check `ck_gym_coordinates_source` und den Index `ix_gym_geocode_due_at`. Vorhandene Koordinaten bleiben, auch früher aus der Adresse ermittelte. Ausnahmsweise in einem Schritt statt über zwei Releases, weil Gymprint noch in keiner Umgebung läuft, die die alte Fassung braucht. Der Entwicklungs-Changeset `dev-data-gyms-coordinates-source` bekommt eine Vorbedingung (`columnExists`, sonst `MARK_RAN`), damit neue Entwicklungsdatenbanken starten.
- **Betrieb:** `ops/photon/` (Image, Index-Skript, Stichprobe, Stub), die systemd-Units `gymprint-photon-index.*`, `GYMPRINT_PHOTON_URL`, die Compose-Dienste `photon-stub` und `photon`, Photon in `http.nonProxyHosts`, die Alarmgruppe `photon` (GeocodingUnavailable, GeocodingSlow, GeocodingIndexOld) mit Tests und die Photon-Kacheln im Dashboard „Gym“ entfallen.
- **Tests:** Der WireMock-Testcontainer bleibt für KI-Anbieter und Websuche, heißt jetzt `WireMockTestcontainer` und startet ohne Zuordnungen. `GeoIT`, `GeoCircuitBreakerTest`, `PhotonClientTest` und die Client-Tests von Adressfeld und `GeocodingService` entfallen.
- **Texte:** „Adressen und Orte“ (OpenStreetMap, ODbL) unter „Über Gymprint“ entfällt, ebenso die Texte des Adressfelds und `error.geo.*`. Die Datenschutzhinweise sagen, dass es keinen Karten- oder Adressdienst gibt und dass der Standort beim Anlegen auf Wunsch zur Lage des Gyms wird; das braucht eine neue Fassung in der Administration (ADR 0020).

## Verworfen

- **Externer Geokodierungsdienst** (z. B. Nominatim der OSMF, kommerzielle Anbieter): Adressen und Standorte gingen an Dritte, mit Auftragsverarbeitung und Nutzungsgrenzen.
- **Gar keine Koordinaten mehr für neue Gyms:** Umkreis, Dublettenprüfung nach Entfernung und Gym-Erkennung liefen nur noch für schon vorhandene Gyms.
- **Koordinaten nachträglich in „Stammdaten ändern“ setzen:** nützlich, aber neue Funktion mit Verlauf und Rückgängig; bei Bedarf als eigene Aufgabe.

## Folgen

- Weniger Betrieb: ein Container, ein Timer, drei Alarme und ein Hintergrundjob weniger; kein ODbL-Hinweis.
- Gyms, die ohne Standort angelegt werden, erscheinen nicht unter „In der Nähe“ und werden nicht erkannt, bis jemand sie vor Ort neu anlegt und die Moderation die Dublette zusammenführt.
- Die Datenschutzhinweise brauchen eine neue Fassung (docs/datenschutz).
