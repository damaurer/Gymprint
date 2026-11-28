# ADR 0087: Spracheingabe in Chat und Erstgespräch, Vorlesen von Antworten

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #114, Epic Sprachbefehle und Spracheingabe
- Anforderungen: FA-AI-12 · FA-ONB-02, FA-ONB-17 · NFA-13 · Abnahmekriterium 16 · Klärung #23 Punkt 8
- Bezug: ADR 0046 (Spracherkennung) · ADR 0074 (Chat im Client) · ADR 0085 (Erstgespräch im Client) · ADR 0086 (Ansagen)

## Kontext

Im Chat und im Erstgespräch soll Sprechen gleichwertig zum Tippen sein. Die Erkennung auf dem Gerät (ADR 0046) war bisher auf das Training beschränkt („Mikrofon nur sichtbar und im Training“). Der Text darf nie von selbst an den Trainer gehen (FA-AI-12), die Aufnahme verlässt das Gerät nie und ist nach der Umwandlung verworfen (NFA-13). Auf Wunsch liest die App Antworten vor (FA-ONB-17).

## Entscheidung

### Erkennung

- `VoiceRecognitionService` bekommt einen dritten Modus `dictate` (`dictate`/`endDictation`), eine Sprechtaste wie im Training, aber höchstens 60 Sekunden (`DICTATION_MAX_SECONDS`, Worker-Nachricht `record` mit `maxSeconds`). Außerhalb des Trainings gibt es weiterhin kein durchgehendes Zuhören (docs/02 §4.3a Stufe 1); das Mikrofon ist nur offen, solange die Aufnahme läuft und die Seite sichtbar ist.
- Voraussetzung ist nur das geladene Sprachmodell auf einem schnell genug gemessenen Gerät (`dictationAvailable`), nicht der Schalter „Sprachbefehle“: Wer im Chat sprechen will, muss keine Sprachbefehle im Training einschalten.
- Whisper verarbeitet höchstens 30 s am Stück: der Worker erkennt längere Aufnahmen in Stücken von 28 s (`transcribeChunks`) und fügt den Text zusammen. Eine zu kurze Aufnahme ergibt einen leeren Text („Nichts verstanden“) statt keiner Antwort.
- Anfangskontext `dictationPrompt`: Begriffe aus Zielen, Muskelgruppen, Equipment, Wochentagen und Häufigkeiten je Sprache, im Chat dazu die Übungen der eigenen, nicht archivierten Pläne; höchstens rund 400 Zeichen. Sprache ist die App-Sprache.
- Texte der Spracheingabe tragen `source: 'dictate'`, erscheinen nicht in der Anzeige des Trainings (`lastText`) und sind nie ein Befehl (`Training` wertet sie nicht aus). Läuft im Training gerade das Zuhören, pausiert es während der Spracheingabe und geht danach weiter; der Text einer beendeten Aufnahme gehört ihr auch dann, wenn schon wieder zugehört wird (`record: true` am Ereignis des Workers).
- Pegel für die Anzeige über einen `AnalyserNode` (nur eine Zahl alle 100 ms, nur während einer Aufnahme). Ton bleibt wie bisher nur im Speicher des Workers; `RecordBuffer.take` leert ihn bei der Übergabe.

### Oberfläche

- `DictationService` (`core/voice/dictation.service.ts`) führt den Ablauf: Erklärung vor der ersten Abfrage des Browsers (einmal je Gerät, `micExplained`; entfällt bei schon erteilter Erlaubnis), ohne Modell das Angebot zum Download mit Größe und WLAN-Hinweis, Zeitanzeige, Abbruch nach 60 s, Umwandlung, Ergebnis je Eingabefeld (`owner`). Ein abgelehntes Mikrofon zeigt, wo es sich einschalten lässt.
- Baustein `gp-voice-input` (Schaltfläche im Eingabefeld, wird zur Stopp-Taste) und `gp-voice-input-status` (Zeile „HÖRT ZU · 0:07“ mit Pegelbalken, „Wird in Text umgewandelt …“, Fortschritt des Downloads, Hinweise) unter `shared/voice-input/`. Der erkannte Text wird an das Eingabefeld angehängt (Tippen und Sprechen lassen sich abwechseln), der Fokus steht danach im Feld; gesendet wird nur über „Senden“ bzw. Enter. Auf zu langsamen Geräten fehlt das Mikrofon mit Hinweis, ohne Browserunterstützung oder ohne Modell auf dem Server fehlt es ganz; Tippen bleibt immer vollständig.
- Langes Drücken der KI-Schaltfläche: Vibration, Chat öffnen (ab 1200 px das Seitenpanel, sonst `/coach`) und über `ShellStateService.dictationRequested` sofort die Aufnahme starten. Ist der Chat gesperrt (offline, Trainer aus), zeigt er seinen Hinweis aus #101 und nimmt nicht auf.
- Tastatur (Klärung #23 Punkt 8): `M` außerhalb von Textfeldern und Strg+M überall starten und beenden die Aufnahme in Chat und Erstgespräch (Gruppen „KI-Trainer“ und „Erstgespräch“ in der Übersicht).

### Vorlesen

- `ReadAloudService` (`core/voice/read-aloud.service.ts`): Schalter „Antworten vorlesen“ im Menü von Chat und Erstgespräch, je Gerät gespeichert (`readAnswers`). Gelesen wird über die Sprachausgabe des Browsers (wie die Ansagen aus ADR 0086) nur die fertige Antwort, die diese Ansicht entstehen sah, ohne Markdown-Zeichen (`speakableText`, auf Basis von `parseMarkdown`), in Stücken bis 200 Zeichen an Satzgrenzen.
- Eine neue Eingabe (Tippen, Senden, Antwortvorschlag) oder eine Aufnahme stoppt das Vorlesen; während des Vorlesens wird also nie aufgenommen. Beim Stoppen hebt `VoiceMuteService.unmute` die Stummschaltung der Erkennung sofort auf, damit die Aufnahme nicht die geschätzte Restdauer verliert.

## Begründung

- Ein Modus im vorhandenen Dienst statt einer zweiten Erkennung hält Mikrofon, Worker und Modell an einer Stelle; das Zusammenspiel mit dem Zuhören im Training bleibt beherrschbar.
- Text ins Eingabefeld statt direkt senden lässt Korrekturen zu und erfüllt FA-AI-12; die Erklärung vor der Abfrage erhöht die Zustimmung, weil der Browser nur einmal fragt.

## Folgen

- Die Regel „Mikrofon nur im Training“ aus ADR 0046 gilt jetzt für das Zuhören; die Spracheingabe nimmt außerhalb des Trainings nur auf Antippen, Kürzel oder langes Drücken auf.
- Geänderter Worker: neue Fassung des Sprachpakets, Geräte laden die Laufzeit beim nächsten Update neu.
- Der Test mit echtem Modell und Mikrofon aus einer Datei (`voice.e2e.ts`) braucht ein Sprachmodell auf dem Server und läuft im nächtlichen CI-Lauf; manuelle Prüfung auf Android und iOS steht im PR aus.
