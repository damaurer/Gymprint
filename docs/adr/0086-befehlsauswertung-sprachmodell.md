# ADR 0086: Befehlsauswertung durch das Sprachmodell, Ansagen und Fragen an den Trainer

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #113, Epic Sprachbefehle und Spracheingabe
- Anforderungen: FA-VOICE-06b, FA-VOICE-07, FA-VOICE-08 · TNFA-00 · E-31
- Bezug: ADR 0046 (Spracherkennung) · ADR 0047 (Grundbefehle) · ADR 0069 (KI-Plattform) · ADR 0070 (Anonymisierung) · ADR 0074 (Chat im Client)

## Kontext

Die Grundbefehle (ADR 0047) verstehen eine feste Grammatik. Mit Verbindung soll die App auch frei Formuliertes verstehen („das waren nur sieben, nicht acht“) und Fragen an den Trainer weitergeben, ohne die Erfassung zu unterbrechen. Ein schnelles Modell (Zweck „Sprachbefehle“, E-31) liefert dafür nur Absicht und Werte; gespeichert wird über dieselbe geprüfte Ausführung wie beim Tippen. Antwortet es nicht schnell genug oder ist die App offline, gelten die Grundbefehle. Dazu kommen Ansagen (FA-VOICE-07).

## Entscheidung

### Server

- Eigener Endpunkt `POST /api/voice/interpret` (`VoiceResource`, `VoiceInterpretService`), kein Agentenlauf, keine Werkzeuge, nichts wird gespeichert. Aufruf über `AiGateway.client(owner, AiTask.VOICE_COMMAND)` (Zweck `VOICE`): Zugriffsprüfung (Einstellung der Person, globaler Schalter, aktive Konfiguration, freigegebener Anbieter) und Anonymisierung wie überall. Ohne Konfiguration für Sprachbefehle 503 `not_configured`; der Chat-Zweck springt nicht ein.
- Der Client schickt den Text, der den Vorfilter passiert hat, mit dem angezeigten Zusammenhang (Übung als ID, Erfassungsart, Satznummer und -zahl, Seite, Ziel-, angezeigte und letzte Werte, Einheit, Namen der Geräteeinstellungen, laufende Pause, offene Rückfrage). Der Server ergänzt die Übung: Name und Slug-ID für Übungen für alle, eigene Übungen nur als Platzhalter (`ExerciseRefs`); fremde oder unbekannte IDs entfallen. Unbekannte Wertfelder entfallen.
- Prompt, Schema und Prüfung nur in `VoiceCommandPrompt`: genau eine Absicht aus der festen Liste (`INTENTS`, Namen wie `VoiceIntent` im Client, dazu `coach` und `none`), Werte (`value`, `kind`, `unit`), `seconds`, `reason`, `question`, `side`, `name`, `setting`, `planned`, `confidence`. Strukturierte Ausgabe mit Schema (nativ, wo der Anbieter es kann, sonst Formatanweisung); gelesen wird tolerant: unbekannte Absicht, fehlende Pflichtangaben oder kaputtes JSON ergeben `none` mit Sicherheit 0, Werte außerhalb der Bereiche entfallen, nur die Felder der Absicht bleiben.
- Grenzen: eigene Ratenbegrenzung `voice-interpret` (3 Aufrufe je 3 Sekunden und Person), zählt nicht zum Tageskontingent des Chats. Ist der Trainer für die Person oder global aus, geht nichts an den Anbieter.
- Kennzahlen ohne Personenbezug: `gymprint.voice.interpret` (Dauer je Ausgang `ok`/`unavailable`/`failed`, p95), `gymprint.voice.intents` (Absicht), aus dem Training zusätzlich `gymprint.voice.commands{result=basic_only}` (mit den Grundbefehlen ausgewertet, `state.voiceStats.basicOnly` → `clientMetrics.voiceBasicOnly`). Mit den vorhandenen Zählern (ausgeführt, rückgängig, nicht verstanden) ergeben sich alle Anteile aus dem Issue.

### Client

- Nur über `VoiceInterpreterService` (`core/voice/voice-interpreter.service.ts`): fragt nur, wenn online und „KI-Trainer verwenden“ an ist (sonst verlässt kein Text das Gerät); Zeitbudget 1,5 s (`VOICE_INTERPRET_TIMEOUT`), danach wird die Anfrage abgebrochen und eine späte Antwort verworfen. Meldet der Server „Trainer aus“, „nicht eingerichtet“ oder „Anbieter gesperrt“, fragt der Dienst 5 Minuten lang nicht. `basicOnly` steuert den Hinweis „Nur Grundbefehle“ an der Mikrofonfläche (offline, Trainer aus, zuletzt zu langsam oder fehlgeschlagen). Abbildung auf `VoiceIntent` über `toInterpretation`; Sicherheit unter 0,6 heißt unsicher.
- Im Training (`Training.onVoice`): „Ja“ und „Nein“ auf eine offene Rückfrage sofort lokal; sonst das Modell, ohne Antwort die Grundbefehle (`runBasic`). Ein neuer Befehl überholt eine noch laufende Auswertung (laufende Nummer). Ausgeführt wird über `runVoice` wie bei den Grundbefehlen (Plausibilität, Band, „Rückgängig“ 5 s, Ansage). Unsicher: Werte fragt die Plausibilitätsprüfung immer nach („62,5 kg?“), andere Absichten mit ihrem Namen („Nächste Übung?“), jeweils mit „Ja“ und „Nein“ im Band (`TrainingRueckfrage`). `none` ergibt „Nicht verstanden“.
- Frage an den Trainer: Absicht `coach` schickt den Text über `CoachService.send` als Chatnachricht „Aus dem Training: …“ (`quiet`: kein Toast). Die Erfassung läuft weiter; die Antwort erscheint als `gp-coach-answer` oben im Training (schließbar, nach 20 s weg) und im Chat. Offline, Trainer aus, Kontingent erschöpft oder ein laufender Lauf: „Fragen an den Trainer gehen gerade nicht“. Unsichere Fragen werden erst bestätigt.
- Ansagen (FA-VOICE-07) über die Sprachausgabe des Browsers (`VoiceFeedbackService.announce`, mit Kopfhörern über die normale Audioausgabe): „Noch 10 Sekunden“ und „Los geht's“ am Pausenende (`announceRest`), nächster Satz mit Zielwerten (`announceNext`), Bestätigung erfasster Sätze (`announceConfirm`, Standard an wie bisher). Einzeln schaltbar unter Einstellungen → Sprachbefehle, nur für dieses Gerät (`DeviceSettingsService`); der Ton des Geräts muss an sein. Während jeder Ansage meldet `VoiceMuteService` Stille, die Erkennung wertet nichts aus.
- „Sprache der Befehle“ (`voiceLanguage`: wie die App, Deutsch, Englisch) gilt für Erkennung, Modell und Ansagen dieses Geräts (`commandLanguage`). Damit ist ADR 0047 Punkt 9 überholt.

## Begründung

- Ein eigener, schlanker Endpunkt statt Agentenlauf hält die Antwortzeit klein (TNFA-00: online unter 2,5 s bis zur Bestätigung) und schließt Werkzeuge und Speichern durch das Modell aus.
- Dieselbe Ausführung wie bei den Grundbefehlen garantiert gleiche Daten wie beim Tippen; das Modell ergänzt nur das Verstehen.
- Unsicherheit als Rückfrage statt Ausführung schützt vor verhörten Werten.

## Folgen

- Die Erkennungsquote gegen das echte Modell (Mistral Small, Abnahmekriterium des Issues) ist in der Sandbox nicht messbar (kein Schlüssel); der Katalog in `VoiceInterpretIT` (`ai/replay/0113-voice.json`) prüft Weg und Prüfung mit aufgezeichneten Antworten. Aufzeichnungen gegen das echte Modell entstehen lokal mit `gymprint.ai.record-dir`.
- Die Messung „unter 2,5 s auf einem Mittelklasse-Smartphone“ steht aus (Maurer). Verfehlt sie das Ziel, führen eindeutige Grundbefehle sofort lokal aus und das Modell fragt nur den Rest (Umsetzungsempfehlung des Issues); bis dahin geht online alles über das Modell.
- Eine Frage an den Trainer belegt das Tageskontingent des Chats wie jede Nachricht und ist nicht möglich, solange ein Lauf aktiv ist.
