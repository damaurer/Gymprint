# Gymprint – Offene Entscheidungen

Die Planungsdokumente gehen bei den folgenden Punkten von einer Annahme aus. Sie sollten vor Beginn der Umsetzung bestätigt oder geändert werden.

| Nr. | Thema | Annahme in den Dokumenten | Alternativen |
|---|---|---|---|
| E-01 | Hosting des Sprachmodells | Selbst betriebener Inferenzdienst mit OpenAI-kompatibler Schnittstelle, kein externer Anbieter | Externer Anbieter mit Auftragsverarbeitung; hybrid (lokal als Standard, extern als Ausweich) |
| E-02 | Modellgröße | Serverseitig ein Instruktionsmodell mit 3 bis 8 Mrd. Parametern auf GPU | Weiterhin kleines Modell (1,2 Mrd., wie in LOCALlift) auf CPU, dafür geringere Qualität und Parallelität |
| E-03 | KI-Integration im Backend | Spring AI | Eigene schlanke Client-Schicht ohne Framework |
| E-04 | Offline-Umfang | Aktives Training und Ernährungseinträge offline schreibbar, alles andere nur lesend | Vollständige Offline-Bearbeitung inklusive Pläne (deutlich höherer Aufwand für Konfliktbehandlung) |
| E-05 | Registrierung | Offene Selbstregistrierung mit E-Mail-Verifizierung | Nur auf Einladung; nur externe Identitätsanbieter |
| E-06 | Plan teilen | Teilen-Link nur für angemeldete Personen | Öffentliche Vorschau ohne Anmeldung |
| E-07 | Zielgruppe | Einzelpersonen, jede Person sieht nur eigene Daten | Später Trainer-Kunden-Beziehungen |
| E-08 | Betriebsumgebung | Container auf eigenem Server oder beliebiger Container-Plattform in der EU | Konkrete Plattform festlegen (z. B. Kubernetes-Cluster, einzelner VPS mit Docker Compose) |
| E-09 | Paketmanager Frontend | npm als JHipster-Standard | pnpm wie in LOCALlift, falls die JHipster-Version es unterstützt |
| E-10 | Designname | „Gymprint Monolith", Werte aus LOCALlift übernommen | Eigene Akzentfarbe und Schriften für Gymprint |
