# ADR 0118: Animationen der Übungen aus eigener Blender-Produktion

- Status: angenommen
- Datum: 12.12.2026
- Anforderungen: TNFA-01 · NFA-07 (optional, Epic #22)
- Bezug: Issues #136, #137, #138 · ADR 0013 (Service Worker) · ADR 0029 (Übungsbibliothek) · docs/06

## Kontext

Die Übungsbibliothek erklärt die Ausführung nur mit Text. Wer neu im Training ist, versteht daraus oft nicht, wie sich der Körper bewegt. Maurer hat am 15.11.2026 eine eigene 3D-Produktion gewählt, am 17.11.2026 das Modell Open Anatomy 3D mit dem Helm „Marshmallow mit Orbit“ und am 12.12.2026 bestätigt, dass die Übungen mit Blender gerendert werden. Fremde Animationen dürfen nicht kopiert werden, die Medien müssen offline nutzbar sein.

## Entscheidung

- **Herstellung:** `tools/animation` rendert mit Blender als Python-Paket (`bpy`, Cycles auf der CPU) je Übung einen Clip aus Schlüsselposen (`uebungen/<datei>.json`, absolute Winkel je Knochen, Ablauf in Bildern). Arbeitende Muskeln leuchten in den Farben der App (Hauptmuskel stärker). Eine Probe ergab rund 5 s je Bild bei 480 px und 16 Samples auf 4 Kernen, also etwa 4 Minuten je Übung; die ganze Bibliothek braucht damit keine Grafikkarte.
- **Modell und Lizenz:** nur Open Anatomy 3D (`anatomy-male.glb`, CC BY 4.0, Anatomie aus BodyParts3D © DBCLS, CC BY 4.0). Das frühere Rig aus Z-Anatomy (CC BY-SA) gehört nicht zur Pipeline. Die Namensnennung mit Link, Lizenz und Hinweis auf die Änderungen steht unter „Über Gymprint“.
- **Format:** 480 × 480 Pixel, 24 Bilder je Sekunde, eine Wiederholung von etwa 2 s als Endlosschleife, ohne Ton; zuerst VP9 in WebM (frei von Lizenzgebühren, auch in Chromium-Builds ohne H.264), als Rückfall H.264 (Main) in MP4 mit `faststart`; dazu ein Standbild aus der Arbeitsphase als WebP. Der Browser lädt nur die erste Quelle, die er abspielen kann. Gemessen: etwa 25 bis 40 KB je Clip, 5 bis 10 KB je Standbild. Grenzen je Übung: Clip 300 KB, Standbild 80 KB, 6 s. AV1 lohnt bei dieser Größe nicht.
- **Ablage und Auslieferung:** Clips, Standbilder und `manifest.json` liegen in `frontend/public/exercise-media/` und kommen mit der App aus (`/exercise-media/`). Dateinamen tragen die ersten acht Zeichen der SHA-256-Prüfsumme (`ex-squat-1a2b3c4d.mp4`), deshalb gelten sie ein Jahr als unveränderlich (`StaticCacheFilter`). Das Manifest ordnet Übungen über ihren Slug zu; Format in `docs/formate/uebungsmedien.schema.json`, Übernahme und Prüfung mit `node frontend/tools/exercise-media.mjs` (`publish`, `check`; Test in `pnpm test:pwa`). Für die ganze Bibliothek ergeben sich rund 100 MB (beide Formate); sollte der Satz deutlich größer werden, zieht er in ein eigenes Volume wie das Sprachmodell (ADR 0046).
- **Offline:** Der Service Worker legt Clips und Standbilder beim ersten Abruf in die Ablage `gp-exercise-media` (gespeichert zuerst, höchstens 600 Dateien, die ältesten gehen zuerst) und beantwortet `Range`-Anfragen aus der ganzen Datei. Das Manifest fragt er zuerst beim Netz. Die Ablage überlebt Updates der App. Nicht im Vorab-Cache, damit die Installation klein bleibt.
- **Anzeige:** `gp-exercise-media` zeigt den Clip im Abschnitt „Ausführung“ des Übungsdetails, stumm in Schleife mit Standbild als Platzhalter. Er startet nur sichtbar, hält außerhalb des Sichtbereichs an und hat eine Schaltfläche zum Anhalten (WCAG 2.2.2). Bei „Bewegung reduzieren“ (App oder System) und im Datensparmodus (`Save-Data`) startet nichts von selbst; es bleibt das Standbild mit „Animation abspielen“. Ohne Animation steht ein kurzer Hinweis statt einer leeren Fläche. Medien im Client nur über `ExerciseMediaService`.
- **Breite:** Erst die 14 Kernübungen aus dem Prototyp sowie Rumänisches Kreuzheben und Kniebeuge ohne Gewicht. Danach je Bewegungsmuster eine Vorlage, gerendert in Chargen; Maurer sieht je Charge einen Kontaktbogen durch (Entscheidung vom 12.12.2026). Wo keine Vorlage trägt (z. B. sehr unterschiedliche Dehnungen), bleibt der Hinweis.

## Folgen

- Der CSP bleibt unverändert: Medien kommen vom eigenen Server (`default-src 'self'`), ohne `blob:`.
- Vorladen der Übungen aus Plan und Programm, Körperkarte und Einbindung im Training (#138) folgen in eigenen Schritten.
- Neue oder geänderte Posen: JSON in `tools/animation/uebungen/`, rendern, `publish`, Kontaktbogen prüfen. Die alte Fassung einer Übung entfernt `publish` selbst.
