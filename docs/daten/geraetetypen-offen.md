# Gerätetypen: offene Zuordnungen

Erzeugt von `node tools/geraetetypen/vorschlag.mjs` (#132, ADR 0104), nicht von Hand ändern.

Für diese Übungen mit Gerät greift keine Regel sicher. Sie bekommen keinen Gerätetyp, bis jemand entscheidet: in
`docs/daten/geraetetypen-uebungen.json` je Typ eine Zeile mit `"basis": "entschieden"` eintragen (oder eine Zeile
ohne `deviceType` mit `"role": "none"`, wenn die Übung keinen Typ braucht) und das Skript neu laufen lassen. Bis
dahin sind sie nur über die Übungen eines Gerätedatensatzes oder eine Anpassung je Gym ausführbar.

Stand: 74 offen, Fassung 2026.12.1.

| Übung | Name | Equipment |
|---|---|---|
| `ex-seated-hip-adduction` | Adduktoren-Maschine (Seated Hip Adduction) | machine |
| `ex-lunge-sprint` | Ausfallschritt-Sprint | machine |
| `ex-car-deadlift` | Auto-Kreuzheben | other |
| `ex-weighted-bench-dip` | Bank-Dips mit Zusatzgewicht | other |
| `ex-seated-bench-press` | Bankdrücken sitzend | machine |
| `ex-leg-curl` | Beinbeuger (Leg Curl) | machine |
| `ex-leg-curls-laying` | Beinbeuger Liegend | machine |
| `ex-seated-band-hamstring-curl` | Beinbeuger sitzend mit Widerstandsband | other |
| `ex-platform-hamstring-slides` | Beinbeuger-Slides auf der Plattform | other |
| `ex-roman-chair` | Crunch am Roman Chair | machine |
| `ex-leg-raises-standing` | Beinheben Aufrecht | machine |
| `ex-side-to-side-box-shuffle` | Box Shuffle von Seite zu Seite | other |
| `ex-behind-head-chest-stretch` | Brustdehnung mit Händen hinter dem Kopf | other |
| `ex-chest-press` | Brustpresse (Chest Press) | machine |
| `ex-butterfly-narrow-grip` | Butterfly Eng | machine |
| `ex-butterfly-reverse` | Butterfly Reverse | machine |
| `ex-car-drivers` | Car Drivers (Scheibendrehen) | other |
| `ex-assisted-chin-ups` | Chin-ups mit Unterstützung | machine |
| `ex-circus-bell` | Circus Dumbbell | other |
| `ex-conans-wheel` | Conan's Wheel | other |
| `ex-crucifix` | Crucifix-Halten | other |
| `ex-hamstring-stretch` | Dehnung der Oberschenkelrückseite | other |
| `ex-lying-hamstring` | Dehnung der Oberschenkelrückseite liegend | other |
| `ex-peroneals-stretch` | Dehnung der Wadenbeinmuskulatur | other |
| `ex-posterior-tibialis-stretch` | Dehnung des hinteren Schienbeinmuskels | other |
| `ex-chair-leg-extended-stretch` | Dehnung mit gestrecktem Bein auf dem Stuhl | other |
| `ex-chest-and-front-of-shoulder-stretch` | Dehnung von Brust und vorderer Schulter | other |
| `ex-seated-hamstring-and-calf-stretch` | Dehnung von Oberschenkelrückseite und Wade im Sitzen | other |
| `ex-standing-hamstring-and-calf-stretch` | Dehnung von Oberschenkelrückseite und Wade im Stehen | other |
| `ex-it-band-and-glute-stretch` | Dehnung von Tractus iliotibialis und Gesäß | other |
| `ex-diagonal-shoulder-press` | Diagonales Schulterdrücken | machine |
| `ex-drop-push` | Drop Push (Fall-Liegestütz) | other |
| `ex-single-leg-hop-progression` | Einbeinige Sprungfolge | other |
| `ex-single-leg-push-off` | Einbeiniger Abdruck | other |
| `ex-single-leg-stride-jump` | Einbeiniger Schrittsprung | other |
| `ex-single-leg-lateral-hop` | Einbeiniger seitlicher Sprung | other |
| `ex-single-leg-side-glute-press` | Einbeiniges seitliches Gesäßdrücken | machine |
| `ex-cycling` | Fahrrad fahren | other |
| `ex-hand-grip` | Handtrainer (Griffkraft) | other |
| `ex-intermediate-hip-flexor-and-quad-stretch` | Hüftbeuger- und Quadrizepsdehnung für Fortgeschrittene | other |
| `ex-skating` | Inlineskaten | other |
| `ex-pullup-on-fingerboard` | Klimmzug an Leiste | other |
| `ex-weighted-squat` | Kniebeuge mit Zusatzgewicht | other |
| `ex-overhead-lat` | Lat-Dehnung über Kopf | other |
| `ex-intermediate-groin-stretch` | Leistendehnung für Fortgeschrittene | other |
| `ex-lying-bent-leg-groin` | Leistendehnung liegend mit gebeugtem Bein | other |
| `ex-weighted-push-ups` | Liegestütze mit Zusatzgewicht | other |
| `ex-london-bridges` | London Bridges | other |
| `ex-chair-upper-body-stretch` | Oberkörperdehnung am Stuhl | other |
| `ex-otis-up` | Otis-up | other |
| `ex-power-stairs` | Power Stairs | other |
| `ex-quad-stretch` | Quadrizepsdehnung | other |
| `ex-on-your-back-quad-stretch` | Quadrizepsdehnung in Rückenlage | other |
| `ex-standing-elevated-quad-stretch` | Quadrizepsdehnung stehend mit erhöhtem Fuß | other |
| `ex-bicycling` | Radfahren | other |
| `ex-outdoor-cycling` | Radfahren im Freien | other |
| `ex-bodyweight-mid-row` | Rudern mit Körpergewicht | other |
| `ex-backext` | Rückenstrecker (45°) | machine |
| `ex-bag-training` | Sandsacktraining (Boxen) | other |
| `ex-quick-leap` | Schneller Sprung | other |
| `ex-stride-jump-crossover` | Schrittsprung über Kreuz | other |
| `ex-shoulder-dislocates` | Schulter-Dislocates | other |
| `ex-round-the-world-shoulder-stretch` | Schulterdehnung rund um die Welt | other |
| `ex-standing-dowel-shoulder-press` | Schulterdrücken stehend mit Stab | other |
| `ex-jump-rope-basic-jumps` | Seilspringen: Grundsprünge | rope |
| `ex-side-hop-sprint` | Seitsprung-Sprint | other |
| `ex-weighted-sit-ups-with-bands` | Sit-ups mit Widerstandsband | other |
| `ex-sloper-hanging` | Sloper hängen | other |
| `ex-bench-sprint` | Sprint an der Bank | other |
| `ex-chair-squat` | Stuhl-Kniebeuge | machine |
| `ex-lying-t-bar-row` | T-Bar-Rudern liegend | machine |
| `ex-standing-rope-forearm` | Unterarm-Seilwickeln stehend | other |
| `ex-sledgehammer-swings` | Vorschlaghammer-Schläge | other |
| `ex-sitting-calf-raises` | Wadenheben Sitzend (Sitting Calf Raises) | machine |
