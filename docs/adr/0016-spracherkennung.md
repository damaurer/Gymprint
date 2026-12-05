# ADR 0016: Spracherkennung im Browser (Spike #40, E-46)

- Status: Vorgeschlagen. Entscheidung nach den Messungen auf echten Geräten (Maurer, 25.11.2026).
- Beteiligte: Maurer, Claude
- Bezug: #40, E-25, E-29, E-46, FA-VOICE-06, FA-VOICE-06a, docs/02 §2, Umsetzung in #73

## Kontext

Die App erkennt Sprachbefehle auf dem Gerät mit einem kleinen Whisper-Modell (E-25). Offen sind Modellgröße, Laufzeit, Quantisierung und Sprachaktivitätserkennung (VAD). Ziele aus #40: mindestens 95 % der Zahlen und Befehlswörter im Testkatalog, unter 1 s vom Sprechende bis zum Text, Modell unter 100 MB, auf einem Mittelklasse-Android, einem iPhone und einem Desktop.

Die Messung braucht echte Geräte und Aufnahmen im Studio. Maurer hat am 24.11.2026 entschieden: Claude baut den Prototyp mit Messseite, Maurer misst auf den Geräten.

## Prototyp

`spikes/voice/` (Anleitung in der README): eigenes Paket mit derselben pnpm-Härtung wie `frontend/` (ADR 0002), nicht Teil des App-Builds. Es vergleicht transformers.js (ONNX Runtime Web, WebGPU und WASM) und whisper.cpp (WASM) mit `tiny` und `base`, jeweils mehrsprachig und quantisiert, dazu Silero VAD. Testkatalog mit 41 Sätzen auf Deutsch und Englisch, künstlicher Lärm mit 10, 5 und 0 dB, Auswertung von Zahlen und Befehlswörtern, Zeiten, Download, Speicher, Akku und Bildschirmsperre, Export als JSON und CSV.

## Erkenntnisse ohne Messung

Aus dem Bau des Prototyps (in Chromium geprüft: Seite, VAD, Aufnahme in OPFS, Laden der Laufzeiten). Hugging Face ist in der Cloud-Umgebung gesperrt; bei der Prüfung am 26.11.2026 lief der ganze Katalog mit transformers.js · WASM, `whisper-tiny` q8 vom eigenen Server (gleiche Dateien aus einem npm-Paket) und synthetischer Stimme (espeak-ng) durch, mit und ohne Anfangskontext. Die Quoten der Robotersprache taugen nicht als Messwert, zeigen aber, dass Laden, Erkennung, Kontext und Auswertung funktionieren. whisper.cpp und WebGPU sind dort nicht mit Modell geprüft.

1. **Header:** whisper.cpp als WASM (`@transcribe/shout`) läuft nur mit `SharedArrayBuffer`, also mit `Cross-Origin-Opener-Policy: same-origin` und `Cross-Origin-Embedder-Policy: require-corp` (oder `credentialless`). transformers.js läuft ohne, mit WASM dann aber nur in einem Thread; mit WebGPU ist das egal. COOP/COEP für die ganze App hieße: jede fremd eingebettete Ressource (Karten-Kacheln für Gyms #85, Bilder) braucht CORS oder CORP. Das ist die wichtigste Folge für #31 und #73.
2. **CSP:** Die App-CSP aus ADR 0006 hat `'wasm-unsafe-eval'` und `worker-src 'self' blob:` schon. Bleiben die Modelle auf dem eigenen Server (empfohlen), bleibt `connect-src 'self'`. Werden sie von Hugging Face geladen, kämen `https://huggingface.co https://*.huggingface.co https://*.hf.co` dazu, und jedes Gerät meldete sich bei einem Dritten. Der Spike-Server prüft die CSP ohne Inline-Skripte; Verstöße zeigt die Seite an.
3. **Downloadgröße:** Zum Modell kommt die Laufzeit. ONNX Runtime Web: 3,7 MB (WASM) bzw. 6,6 MB (mit WebGPU) komprimiert. whisper.cpp: 0,5 MB. Silero VAD: 1,9 MB plus ein eigenes ONNX Runtime, wenn die Versionen nicht übereinstimmen; in der App muss es eine gemeinsame Version geben.
4. **Anfangskontext:** transformers.js 4.3.2 reicht `prompt_ids` nicht an Whisper weiter (im Code auskommentiert). Der Prototyp baut den Kontext deshalb selbst über `decoder_input_ids` (experimentell, in Chromium mit tiny q8 geprüft; mit synthetischer Stimme stieg die Quote deutlich). `@transcribe/transcriber` 3.0.1 reicht `initial_prompt` von whisper.cpp gar nicht durch. Den Einfluss des Kontexts kann der Spike also nur für transformers.js messen; für whisper.cpp bräuchte es einen eigenen WASM-Build.
5. **Pakete:** `@huggingface/transformers` bringt für Node `onnxruntime-node` (Installationsskript lädt Binärdateien, rund 290 MB) und `sharp` mit. Beide werden im Browser nicht gebraucht; ihre Skripte sind in `allowBuilds` abgelehnt. Für die App ist das ein Grund, die Web-Ausgabe gezielt einzubinden, statt das ganze Paket zu installieren (Entscheidung in #73).
6. **Quantisierung:** `onnx-community/whisper-tiny` und `-base` haben kein q4f16; der Prototyp bietet es nicht an. q4 ist bei Whisper nicht kleiner als q8: der Decoder von tiny wiegt in q4 86,7 MB, in q8 30,7 MB (base: 124 gegen 53,7 MB). Ohne WebGPU-Adapter fällt transformers.js nicht selbst auf WASM zurück.
7. **Ablage:** Modelle und Aufnahmen liegen im Origin Private File System, der Download setzt per HTTP-Range fort. Wo `createWritable` fehlt (ältere Safari-Versionen), fällt der Prototyp auf Cache Storage ohne Fortsetzen zurück; die Geräteliste zeigt, welcher Weg gilt.

## Messtabelle

Wird aus den exportierten CSV-Dateien gefüllt. Quote = erkannte Zahlen und Befehlswörter / erwartete. Zeit = Median vom Sprechende bis zum Text (ohne die VAD-Wartezeit).

| Gerät | Laufzeit | Modell | Lärm | Quote | Zahlen | Befehle | Zeit (Median / p90) | Laden | Download | Speicher | Akku 10 min |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Mittelklasse-Android | … | tiny q8 | ohne / 10 / 5 / 0 dB | | | | | | | | |
| iPhone | … | | | | | | | | | | |
| Desktop | … | | | | | | | | | | |

## Offene Plattformfragen (Messung auf den Geräten)

- Mikrofon in der installierten iOS-PWA und Verhalten bei Bildschirmsperre (der Dauertest protokolliert Sichtbarkeit und Frames).
- WebGPU auf dem Mittelklasse-Android und im iPhone (Safari 26).
- Dauerhafte Ablage (`navigator.storage.persist()`) und Fortsetzen eines abgebrochenen Downloads.
- Silero VAD v5 gegen legacy im Lärm, und ob eigene Signaltöne als Sprache gelten.

## Entscheidung

Folgt nach der Messung. Vorläufige Empfehlung, falls die Messwerte sie tragen: transformers.js mit `whisper-tiny` q8 (WebGPU, wo vorhanden, sonst WASM in einem Thread), Silero VAD v5 mit derselben ONNX-Runtime-Version, Modelle vom eigenen Server. Damit braucht die App kein COOP/COEP. Erreicht tiny die 95 % im Lärm nicht, ist `base` q8 der nächste Kandidat; whisper.cpp nur, wenn es deutlich schneller ist und wir COOP/COEP in Kauf nehmen.

## Folgen

- #31 bzw. #73: COOP/COEP nur, wenn whisper.cpp oder WASM mit mehreren Threads gewählt wird; sonst keine Änderung an Headern und CSP.
- #73: Modelldateien als versionierte statische Dateien vom eigenen Server, nicht im Precache des Service Workers (ADR 0013), Download nach Rückfrage mit Fortsetzen (FA-VOICE-06a).
- docs/02 §2 und docs/05 E-46 sind nachgetragen; der Satz zum Anfangskontext in docs/02 gilt nur, wenn die Laufzeit ihn unterstützt.
