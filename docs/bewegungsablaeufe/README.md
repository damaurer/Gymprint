# Bewegungsabläufe der Übungen

Je Übung eine Datei `<bewegungsmuster>/<slug>.md` mit dem Soll-Ablauf, so genau, dass eine Animation (ADR 0118,
Epic #327) ohne weitere Quelle danach gebaut und geprüft werden kann. Die Beschreibung ist maßgeblich; die
Gelenkwinkel der bisherigen Bewegungsdateien sind es nicht. Grundlage sind der Ausführungstext im Grundbestand
(`docs/daten/uebungen-grundbestand.json`) und die übliche Lehrmeinung zur Technik; wo der Text etwas offenlässt, legt
die Beschreibung einen Wert fest und sagt das.

## Bezugsfigur

Alle Maße gelten für die Figur der Animation (Open Anatomy 3D, männlich), aufrecht stehend, Füße hüftbreit:

| Punkt | Höhe über Boden | Abstand |
|---|---|---|
| Scheitel | 180 cm | |
| Augen | 166 cm | |
| Schultergelenke | 141 cm | 33 cm auseinander |
| Ellbogen (Arm hängt) | 112 cm | |
| Handgelenke (Arm hängt) | 88 cm | |
| Griffmitte der Hand (Arm hängt) | 80 cm | 8 cm unter dem Handgelenk |
| Hüftgelenke | 90 cm | 14 cm auseinander |
| Kniegelenke | 45 cm | |
| Sprunggelenke | 5 cm | |

Längen: Oberarm 29 cm, Unterarm 25 cm, Hand 16 cm, Oberschenkel 45 cm, Unterschenkel 40 cm, Fuß 17 cm (Ferse bis
Zehenspitze 25 cm), Rumpf Hüftgelenk bis Schultergelenk 51 cm. Schultergelenk bis Griffmitte bei gestrecktem Arm
62 cm, bis Handgelenk 54 cm.

### Abgeleitete Maße (für alle Beschreibungen verbindlich)

| Lage | Werte |
|---|---|
| Stand, Arme gestreckt über Kopf | Griffmitte 203 cm, mit hochgezogenen Schultern 207 cm; auf Zehenspitzen 213 cm |
| Sitz auf Höhe s (Flachbank 44 cm, Maschinen meist 45–48 cm) | Hüftgelenke s + 9 cm, Schultergelenke s + 60 cm, Augen s + 85 cm, Griffmitte über Kopf s + 122 cm (Sitz 48: Hüfte 57, Schultern 108, Griff 170) |
| Kniestand (Oberschenkel senkrecht) | Hüftgelenke 50 cm, Schultergelenke 101 cm, Kinn 113 cm |
| Hang an der Klimmzugstange (Oberkante 225 cm), schulterbreit | Schultergelenke 163 cm (aktiv 167), Hüftgelenke 112 cm, Knie 67 cm, Fußsohlen 22 cm über dem Boden; breiter Griff hebt die Schultern (Handmitten 80 cm: 168, 120 cm: 181) |
| Klimmzug oben (Kinn 3 cm über der Stange) | Schultergelenke 214 cm |
| Stütz auf gestreckten Armen (Liegestütz) | Schultergelenke 59 cm; Unterarmstütz 33–34 cm |
| Rückenlage am Boden | Schultergelenke 8–10 cm, Hände bei senkrechten Armen 72 cm |
| Rückenlage auf der Flachbank (44 cm) | Schultergelenke 56–60 cm; Kurzhanteln bei senkrechten Armen 118–121 cm; Langhantel beim Bankdrücken (Schulterblätter zurückgezogen, Ellbogen gestreckt) 112 cm |
| Wadenheben | Sprunggelenk 13 cm hinter und 7 cm über dem Fußballen: von flach bis 40° Streckung hebt sich der Körper 7 cm, die Ferse 11 cm; von 15° Dorsalflexion bis 35° Plantarflexion hebt er sich 10 cm, die Ferse steigt von 4 cm unter auf 10 cm über die Kante |

## Richtungen und Winkel

- **Vorn** ist die Blickrichtung in der Ausgangslage, **oben** senkrecht vom Boden weg, **links/rechts** aus Sicht
  der Figur. Strecken in cm, gerundet auf 1 cm; Zeiten in s für ein ruhiges Tempo.
- Gelenkwinkel als **Beugung aus der Neutralstellung**: 0° = gestreckt bzw. aufrechter Stand mit hängenden Armen.
  Knie 90° = rechter Winkel zwischen Ober- und Unterschenkel. Hüfte 90° = Oberschenkel waagerecht vor dem Körper
  bei aufrechtem Rumpf. Schulter: Beugung = Arm nach vorn oben (180° = gestreckt über Kopf), Abspreizen = seitlich
  hoch, Streckung = nach hinten. Ellbogen 0° = gestreckt.
- **Rumpfneigung** gegen die Senkrechte (0° = aufrecht, 90° = waagerecht vorgebeugt). Wirbelsäule „neutral“ heißt:
  natürliche Krümmung, Brustkorb und Becken drehen sich nicht gegeneinander.
- Einseitige Übungen beschreiben die **rechte** Seite als arbeitende Seite, die linke ist dann gespiegelt.

## Aufbau jeder Datei

1. **Kurzbild:** worum es geht, eine Wiederholung in einem Satz.
2. **Gerät und Aufbau:** Höhen, Abstände, Polster, Gewicht in der Animation.
3. **Ausgangsposition:** Körperteil für Körperteil (Kontakt, Füße, Knie, Hüfte und Becken, Wirbelsäule, Schultern und
   Schulterblätter, Kopf, Arme, Hände und Griff).
4. **Ablauf:** Phasen mit Zeitfenster; je Phase, welches Gelenk sich von welchem zu welchem Winkel bewegt und welcher
   Punkt welchen Weg in cm nimmt.
5. **Wege:** Tabelle der wichtigen Punkte (Hand, Gerät, Hüfte, Schulter, Knie) mit Lage am Anfang, Lage am
   Umkehrpunkt und Bahn.
6. **Bleibt ruhig:** was sich nicht bewegen darf.
7. **Nicht zeigen:** Fehlerbilder, die in der Animation nicht vorkommen dürfen.
8. **Kamera:** Blickwinkel, aus dem die Bewegung am besten zu sehen ist.
