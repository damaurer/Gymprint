# Sprach-Spike #40

Prototyp und Messseite für die Wahl von Modell, Laufzeit, Quantisierung und Sprachaktivitätserkennung (E-46, ADR 0016). **Kein Produktionscode**: eigenes Paket mit eigener Lockdatei, nicht Teil des App-Builds und nicht im Service Worker. Die Oberfläche ist bewusst nur deutsch und ohne Design-Tokens.

## Kandidaten

| Laufzeit | Paket | Modelle | Quantisierung | Hinweis |
|---|---|---|---|---|
| transformers.js · WebGPU | `@huggingface/transformers` 4.3.2 (ONNX Runtime Web) | `onnx-community/whisper-tiny`, `-base` | fp16, q4, fp32 | ohne WebGPU-Adapter meldet die Seite einen Fehler; dann WASM wählen |
| transformers.js · WASM | dasselbe | dasselbe | q8, q4, fp32 | mehrere Threads nur mit COOP/COEP |
| whisper.cpp · WASM | `@transcribe/shout` 1.0.7 + `@transcribe/transcriber` 3.0.1 | `ggml-tiny`, `ggml-base` | q5_1, q8_0 | braucht SharedArrayBuffer, also COOP/COEP |
| VAD | `@ricky0123/vad-web` 0.0.31 (Silero) | v5, legacy | – | eigenes ONNX Runtime Web 1.31.1 |

Alle Erkennungen laufen außerhalb des Hauptthreads: transformers.js im eigenen Web Worker, whisper.cpp in seinen pthread-Workern.

## Starten

```bash
cd spikes/voice
corepack enable
pnpm install --frozen-lockfile
pnpm fetch-models     # einmalig, siehe unten „Modelle vom eigenen Server“
pnpm start            # baut nach dist/ und startet https://<rechner>:8443/ (mit certs/) bzw. http://localhost:8443/
pnpm test             # Auswertung, Katalog, Lärmmischung, WAV
```

Der Server setzt dieselben Header, die die App bräuchte (COOP/COEP, CSP ohne Inline-Skripte). `NO_ISOLATION=1 pnpm serve` schaltet COOP/COEP ab, um den Unterschied zu messen. `LOCAL_ONLY=1 pnpm serve` erlaubt in der CSP nur den eigenen Server.

**Auf dem Handy** braucht das Mikrofon einen sicheren Kontext:

- Android: USB-Debugging, in Chrome `chrome://inspect` → „Port forwarding“ 8443 → `localhost:8443`. Dann gilt `http://localhost:8443` als sicher.
- iPhone und Android ohne Kabel: Zertifikat erzeugen, z. B. mit `mkcert -install && mkcert -key-file certs/key.pem -cert-file certs/cert.pem <IP-des-Rechners>`, das Stammzertifikat auf dem Gerät vertrauen und `https://<IP>:8443/` öffnen. Für die installierte PWA auf iOS die Seite über „Zum Home-Bildschirm“ hinzufügen.

**Modelle vom eigenen Server** (empfohlen für die Messung, entspricht dem späteren Betrieb): `pnpm fetch-models` lädt tiny und base aller Quantisierungen nach `models/` (rund 1,25 GB: tiny 0,4 GB, base 0,8 GB je mit whisper.cpp; `pnpm fetch-models tiny` nur tiny). Bricht ein Download ab, das Skript einfach erneut starten; fertige Dateien werden übersprungen. In der Seite dann „Quelle: Eigener Server“ wählen.

## Messen

1. **Gerät**: Namen eintragen, „Speicher dauerhaft anfordern“. Die Liste zeigt u. a. `crossOriginIsolated`, WebGPU, OPFS und den Speicherplatz.
2. **Laufzeit und Modell** wählen, „Modell laden“. Gemessen werden Ladezeit (inkl. erstem Lauf), Download und Speicher.
3. **Testkatalog** (`catalog/katalog.json`, 41 Sätze, Deutsch und Englisch): je Satz vorlesen und aufnehmen, am besten im Studio mit echtem Hintergrund. Die Aufnahmen bleiben im Gerät (OPFS, sonst Cache Storage). Alternativ Dateien `<id>.wav|webm|m4a` einlesen, z. B. einmal am Rechner aufgenommen und auf allen Geräten ausgewertet.
4. **Lärm**: eine Datei mit Studiohintergrund (Musik, Gewichte, Gespräche) wählen. „alle Pegel nacheinander“ wertet ohne Lärm, mit 10, 5 und 0 dB aus.
5. **Katalog auswerten**: Tabelle je Satz, darunter eine Zeile je Lauf mit Quote (Zahlen und Befehle zusammen), Median und p90 der Erkennungszeit.
6. **Anfangskontext**: denselben Lauf mit Haken „Anfangskontext“ wiederholen (nur transformers.js, siehe ADR 0016).
7. **Zuhören wie im Training**: misst die Zeit vom erkannten Sprechende bis zum Text. Die Wartezeit nach Sprechende (Standard 400 ms) kommt dazu. „Signalton abspielen“ prüft, ob eigene Töne als Sprache gelten.
8. **Dauertest 10 Minuten**: Akkustand (nur wo die Battery API vorhanden ist, sonst vorher und nachher ablesen), Frames pro Sekunde und Sichtbarkeit alle 30 s. Währenddessen einmal den Bildschirm sperren, um das Verhalten zu sehen.
9. **Exportieren**: JSON (alles) und CSV (Läufe). Die Dateien bitte an #40 hängen; daraus entsteht die Messtabelle in ADR 0016.

Gezählt wird eine Zahl als erkannt, wenn sie als Ziffer oder Zahlwort (auch „zweiundachtzig fünf“, „eighty two point five“) im Text steht, ein Befehl über die Muster in `src/score.js`. Zusätzliche Zahlen gelten als Fehler, weil sie im Training falsche Werte ergäben.
