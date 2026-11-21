#!/usr/bin/env python3
"""Erzeugt den Klickdummy aus den Screen-Dateien des Design-Canvas "Neon Flow".

Aufruf:
    python3 klickdummy/tools/build.py <ordner-mit-dc-html> <screens.md>

<ordner-mit-dc-html> enthält die Dateien `project/*.dc.html` aus dem Canvas,
<screens.md> ist die Screenliste (design/screens.md) mit IDs und Titeln.
Das Skript schreibt nach klickdummy/screens/*.html und klickdummy/assets/screens.js.
Die Screens selbst werden nicht verändert, nur aus dem Canvas-Format gelöst:
Canvas-Laufzeit entfernt, <helmet> in den <head> gezogen, Links auf .html umgestellt
und die Klickdummy-Leiste eingebunden.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "screens"

# Bereiche für die Übersicht, in der Reihenfolge von design/screens.md
GROUPS = [
    ("Einstieg", ["Willkommen", "Keycloak", "Datenschutz", "Erstgespraech", "ErstgespraechZusammenfassung", "ErstgespraechFormular"]),
    ("Dashboard und Auswertung", ["Main", "DashboardLeer", "GymAuswahl", "Statistik", "Historie", "HistorieDetail"]),
    ("Training", ["TrainingHinweis", "Training", "TrainingRueckfrage", "TrainingEinseitig", "TrainingHalten", "TrainingIntervall", "TrainingAusdauer", "TrainingUeberspringen", "Pause", "PauseBenachrichtigung", "TrainingBeenden", "Ergebnis"]),
    ("Pläne und Übungen", ["Plaene", "PlanMenue", "Programm", "Planvorschlag", "PlanAblehnen", "PlanBearbeiten", "UebungAuswahl", "Konfigurator", "Erfassungsart", "Bibliothek", "BibliothekLeer", "UebungDetail", "UebungNeu", "GeteilterPlan"]),
    ("KI-Trainer", ["KiTrainer", "KiTrainerLeer", "KiTrainerOffline"]),
    ("Ernährung", ["Ernaehrung", "ErnaehrungEintrag"]),
    ("Einstellungen und Profil", ["Einstellungen", "EinstellungenKontrahenten", "EinwilligungWiderrufen", "Profil", "ProfilBearbeiten"]),
    ("Gyms und Geräte", ["GymSuche", "Gym", "HomegymTeilen", "GymVerlauf", "GymNameOrt", "GymHersteller", "GymAbhakliste", "GymEinrichten", "GeraetNeu", "GeraetBearbeiten"]),
    ("Kontrahenten", ["Kontrahenten", "KontrahentenPausiert", "KontrahentenLeer", "KontrahentenAlle", "KontrahentDetail", "KontrahentBeenden", "KontrahentBlockieren", "KontrahentMelden", "Reaktion", "Benachrichtigung", "KontrahentenEinwilligung", "KontrahentenEinwilligung2", "KontrahentenEinwilligung3", "Verbinden", "VerbindenPausiert", "VerbindenBestaetigen", "VerbindenWarten", "VerbindenErfolg", "VerbindenFehler", "ScannenStart", "Scannen", "Zahlencode"]),
    ("Administration", ["Admin", "AdminModeration", "AdminHerstellerquellen", "AdminKi", "AdminReaktionen"]),
    ("Designsystem", ["Stil", "Logo", "Tokens"]),
]

# Fassungen: Schlüssel = Format + Thema (p/t/d = Smartphone/Tablet/Desktop, d/l = dunkel/hell)
SUFFIX = {"pd": "", "pl": "Hell", "td": "Tablet", "tl": "TabletHell", "dd": "Desktop", "dl": "DesktopHell"}
SPECIAL = {
    "Main": {"pd": "Main", "pl": "MainHell", "td": "MainTablet", "tl": "MainTabletHell", "dd": "Desktop", "dl": "DesktopHell"},
    "Training": {"pd": "Training", "pl": "TrainingHell", "td": "TabletTraining", "tl": "TabletTrainingHell", "dd": "TrainingDesktop", "dl": "TrainingDesktopHell"},
}


def variants(sid, available):
    if sid in SPECIAL:
        cand = SPECIAL[sid]
    elif sid.startswith("Admin"):
        cand = {"dd": sid, "dl": sid + "Hell"}
    elif sid in ("Stil", "Logo", "Tokens"):
        cand = {"dd": sid}
    else:
        cand = {k: sid + s for k, s in SUFFIX.items()}
    return {k: v for k, v in cand.items() if v in available}


def convert(src: str, file_id: str, title: str) -> str:
    helmet = re.search(r"<helmet>(.*?)</helmet>", src, re.S)
    head_extra = helmet.group(1).strip() if helmet else ""
    body = re.search(r"<x-dc>(.*?)</x-dc>", src, re.S).group(1)
    body = re.sub(r"<helmet>.*?</helmet>", "", body, flags=re.S).strip()
    preview = re.search(r'"\$preview":\{"width":(\d+),"height":(\d+)\}', src)
    w, h = (preview.group(1), preview.group(2)) if preview else ("390", "844")
    body = re.sub(r'href="([A-Za-z0-9]+)\.dc\.html"', r'href="\1.html"', body)
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Gymprint Klickdummy</title>
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="../assets/gp.css">
{head_extra}
<link rel="stylesheet" href="../assets/klickdummy-screen.css">
<script src="../assets/screens.js"></script>
<script src="../assets/klickdummy.js" defer></script>
</head>
<body data-kd-file="{file_id}" data-kd-w="{w}" data-kd-h="{h}">
<div class="kd-screen">
{body}
</div>
</body>
</html>
"""


def main():
    src_dir = Path(sys.argv[1])
    screens_md = Path(sys.argv[2]).read_text(encoding="utf-8")
    titles = dict(re.findall(r"^\| (\w+) \| (.+?) \|$", screens_md, re.M))
    titles.pop("ID", None)
    available = {p.name[: -len(".dc.html")] for p in src_dir.glob("*.dc.html")}

    grouped = [sid for _, ids in GROUPS for sid in ids]
    missing = set(titles) - set(grouped)
    if missing:
        sys.exit(f"Screens ohne Bereich: {sorted(missing)}")

    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.html"):
        old.unlink()

    manifest = {"groups": [], "screens": {}, "files": {}}
    for gname, ids in GROUPS:
        manifest["groups"].append({"name": gname, "ids": ids})
        for sid in ids:
            v = variants(sid, available)
            manifest["screens"][sid] = {"title": titles[sid], "v": v}
            for key, fid in v.items():
                manifest["files"][fid] = [sid, key]
                src = (src_dir / f"{fid}.dc.html").read_text(encoding="utf-8")
                (OUT / f"{fid}.html").write_text(convert(src, fid, titles[sid]), encoding="utf-8")

    unused = available - set(manifest["files"])
    js = "window.GP_SCREENS = " + json.dumps(manifest, ensure_ascii=False, separators=(",", ":")) + ";\n"
    (ROOT / "assets" / "screens.js").write_text(js, encoding="utf-8")
    print(f"{len(manifest['files'])} Fassungen von {len(manifest['screens'])} Screens geschrieben.")
    if unused:
        print("Nicht zugeordnet:", sorted(unused))


if __name__ == "__main__":
    main()
