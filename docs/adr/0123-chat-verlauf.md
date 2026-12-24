# ADR 0123: KI-Chat beginnt beim Öffnen der App neu, frühere Chats im Chat-Verlauf

- Status: angenommen
- Datum: 24.12.2026
- Aufgabe: Wunsch Maurer vom 24.12.2026 (nicht im Fahrplan #2): „Der Chat soll beim Schließen der App geleert werden und es benötigt eine Chat-Historie.“
- Anforderungen: FA-AI-10 (geändert) · FA-AI-15
- Bezug: ADR 0071 (Agentenlauf, Konversationen) · ADR 0074 (Chat im Client) · ADR 0085 (Erstgespräch im Client)

## Kontext

Bisher zeigte der Chat immer die zuletzt aktive Konversation. Jede Frage hing damit an einem einzigen, endlos wachsenden Gespräch: unübersichtlich, und der Trainer bekam alte, oft unpassende Zusammenhänge mit. „Chat leeren“ war der einzige Weg zu einem frischen Anfang und löschte dabei alles. Der Server führt schon mehrere Konversationen je Person (die ID wählt der Client, `DELETE /api/ai/conversations/{id}` löscht eine), der Client nutzte das nicht.

## Entscheidung

- **Neuer Chat beim Öffnen:** `CoachService` merkt sich die gewählte Konversation nur im Speicher (`selected`). Beim Start der App ist keine gewählt, der Chat zeigt eine neue, leere Konversation mit einer vom Client erzeugten ID. „Geleert“ heißt also: nicht mehr angezeigt, aber nicht gelöscht. Gespeichert wird weiterhin auf dem Server (FA-AI-10), auch offline lesbar über den Spiegel.
- **Ausnahme laufende Antwort:** Verbindet sich der Dienst nach dem Öffnen mit einer noch laufenden Antwort (gespeicherter Lauf, Spiegel mit `streaming`, Abnahmekriterium 4 aus #101), zeigt er deren Konversation. Ein Toast „KI hat geantwortet · Chat öffnen“ öffnet die Konversation der Antwort.
- **Chat-Verlauf** (`CoachHistorySheet`, Schaltfläche im Kopf des Chats): Konversationen des Chats mit Nachrichten, zuletzt aktive zuerst, ohne Erstgespräche (ADR 0085). Titel: `title` des Servers, sonst die erste eigene Nachricht einzeilig, höchstens 80 Zeichen (`conversationTitle`); dazu relative Zeit und Anzahl der Nachrichten. Antippen öffnet die Konversation, weitere Fragen gehen in sie (der Trainer sieht ihren Zusammenhang). Einzeln löschen und „Gesamten Verlauf löschen“ (bisher „Chat leeren“, `DELETE /api/ai/conversations`) nur online, jeweils mit Rückfrage; lesen auch offline.
- **„Neuer Chat“** im Kopf beginnt sofort von vorn, das Chat-Menü hat „Diesen Chat löschen“ statt „Chat leeren“.
- Keine Änderung am Server: Titel leitet der Client ab, damit kein zusätzlicher Modellaufruf und keine neue Spalte nötig sind.

## Folgen

- Die Konversation, die ein Gerät zeigt, ist je Gerät verschieden; die Liste im Verlauf ist auf allen Geräten gleich.
- Alte Konversationen bleiben, bis die Person sie löscht oder das Konto endet (wie bisher, docs/03 B8).
- Die Datenschutzhinweise nennen noch „Chat leeren“; der Text wird mit der nächsten Fassung angepasst (Inhalt unverändert: Konversationen löscht die Person selbst).
