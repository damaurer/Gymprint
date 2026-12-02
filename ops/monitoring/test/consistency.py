"""Prüft die Überwachung gegen Doku und Code (#124, ADR 0097).

- Jede Zeile in docs/03 B6 hat mindestens einen Alarm (Label b6), außer Ausbaustufe 2, und jedes b6-Label ist eine Zeile.
- Jeder Alarm hat severity, component, summary, description und runbook_url auf eine Überschrift in docs/03 B10a
  (Alarme in gymprint.yml auf die eigene, die Prüfung von außen darf Einträge mitnutzen).
- Jeder Alarm kommt in einem promtool-Test vor.
- Dashboards: gültiges JSON, eindeutige uid, Tag gymprint, Datenquellen nur über die festen uids.
- Jede Metrik gymprint_* in Regeln und Dashboards entsteht im Code (Micrometer-Name aus src/main/java) oder in
  deploy/bin/gymprint-backup (Kennzahlen der Datensicherung für node_exporter, #125).
Aufruf: python3 ops/monitoring/test/consistency.py (aus dem Wurzelverzeichnis des Repositorys)
"""
import glob
import json
import re
import sys

import yaml

errors = []
docs = open("docs/03-betriebshandbuch.md", encoding="utf-8").read()


def section(start, end):
    match = re.search(rf"^## {start}\..*?$(.*?)^## {end}\.", docs, re.S | re.M)
    if not match:
        errors.append(f"docs/03: Abschnitt {start} fehlt")
        return ""
    return match.group(1)


b6_rows = {line.split("|")[1].strip() for line in section("B6", "B7").splitlines() if line.startswith("| ") and not line.startswith("| Prüfpunkt")}
b6_rows = {row for row in b6_rows if row and not set(row) <= {"-"}}
runbook = section("B10a", "B11")
anchors = {heading.strip().lower() for heading in re.findall(r"^### (\S+)\s*$", runbook, re.M)}

rule_files = ["ops/monitoring/prometheus/rules/gymprint.yml", "ops/monitoring/external/rules/external.yml"]
test_files = glob.glob("ops/monitoring/prometheus/tests/*.test.yml") + glob.glob("ops/monitoring/external/tests/*.test.yml")
tested = set()
for path in test_files:
    for test in yaml.safe_load(open(path, encoding="utf-8"))["tests"]:
        for case in test.get("alert_rule_test", []):
            if case.get("exp_alerts"):
                tested.add(case["alertname"])

alerts, covered, expressions, referenced = set(), set(), [], set()
for path in rule_files:
    for group in yaml.safe_load(open(path, encoding="utf-8"))["groups"]:
        for rule in group["rules"]:
            if "alert" not in rule:
                continue
            name = rule["alert"]
            if name in alerts:
                errors.append(f"{name}: doppelt")
            alerts.add(name)
            expressions.append(rule["expr"])
            labels, annotations = rule.get("labels", {}), rule.get("annotations", {})
            if labels.get("severity") not in ("critical", "warning"):
                errors.append(f"{name}: severity fehlt oder unbekannt")
            if labels.get("component") not in ("app", "infra"):
                errors.append(f"{name}: component fehlt oder unbekannt")
            for key in ("summary", "description", "runbook_url"):
                if not annotations.get(key):
                    errors.append(f"{name}: Annotation {key} fehlt")
            url = annotations.get("runbook_url", "")
            if not url.startswith("https://github.com/damaurer/Gymprint/blob/develop/docs/03-betriebshandbuch.md#"):
                errors.append(f"{name}: runbook_url zeigt nicht auf docs/03")
            elif url.split("#", 1)[1] not in anchors:
                errors.append(f"{name}: kein Eintrag ### {url.split('#', 1)[1]} in docs/03 B10a")
            elif path.endswith("gymprint.yml") and url.split("#", 1)[1] != name.lower():
                errors.append(f"{name}: runbook_url zeigt nicht auf den eigenen Eintrag")
            referenced.add(url.split("#", 1)[1])
            if name not in tested:
                errors.append(f"{name}: kein promtool-Test, der ihn auslöst")
            if path.endswith("gymprint.yml"):
                b6 = labels.get("b6")
                if b6 not in b6_rows:
                    errors.append(f"{name}: b6 '{b6}' ist keine Zeile in docs/03 B6")
                covered.add(b6)
for row in sorted(b6_rows - covered):
    if "Ausbaustufe 2" not in row:
        errors.append(f"docs/03 B6 '{row}': kein Alarm")
for anchor in sorted(anchors - referenced):
    errors.append(f"docs/03 B10a: Eintrag {anchor} ohne Alarm")

uids = set()
for path in sorted(glob.glob("ops/monitoring/grafana/dashboards/*.json")):
    try:
        dashboard = json.load(open(path, encoding="utf-8"))
    except json.JSONDecodeError as error:
        errors.append(f"{path}: kein gültiges JSON ({error})")
        continue
    if dashboard.get("uid") in uids:
        errors.append(f"{path}: uid doppelt")
    uids.add(dashboard.get("uid"))
    if "gymprint" not in dashboard.get("tags", []):
        errors.append(f"{path}: Tag gymprint fehlt")
    text = json.dumps(dashboard)
    for uid in set(re.findall(r'"uid": "([^"]*)"', text)) - {dashboard.get("uid")}:
        if uid not in ("prometheus", "loki", "alertmanager", "-- Grafana --"):
            errors.append(f"{path}: unbekannte Datenquelle {uid}")
    expressions += re.findall(r'"expr": "((?:[^"\\]|\\.)*)"', text)

code = "".join(open(path, encoding="utf-8").read() for path in glob.glob("src/main/java/**/*.java", recursive=True))
known = {re.sub(r"[.-]", "_", name) for name in re.findall(r'"(gymprint\.[a-z0-9.-]+)"', code)}
# Kennzahlen der Datensicherung schreibt bin/gymprint-backup für node_exporter (#125, ADR 0098)
known |= set(re.findall(r"\b(gymprint_backup_[a-z0-9_]+)", open("deploy/bin/gymprint-backup", encoding="utf-8").read()))
for metric in sorted({m for expr in expressions for m in re.findall(r"\bgymprint_[a-z0-9_]+", expr)}):
    if not any(metric == base or metric.startswith(base + "_") for base in known):
        errors.append(f"Metrik {metric} entsteht nirgends im Code")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"Überwachung stimmig: {len(alerts)} Alarme, {len(covered)} Zeilen aus B6, {len(uids)} Dashboards")
