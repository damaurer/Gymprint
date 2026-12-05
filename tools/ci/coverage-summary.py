#!/usr/bin/env python3
"""Fasst den JaCoCo-Bericht (CSV) als Markdown-Tabelle je Paket zusammen (#29, TNFA-07).

Aufruf: python3 tools/ci/coverage-summary.py target/site/jacoco/jacoco.csv >> "$GITHUB_STEP_SUMMARY"
Der Grenzwert von 80 % wird bis Phase 3 nur gemeldet, nicht erzwungen.
"""

import csv
import sys
from collections import defaultdict

THRESHOLD = 80.0


def percent(covered: int, missed: int) -> float | None:
    total = covered + missed
    return None if total == 0 else 100.0 * covered / total


def cell(value: float | None) -> str:
    if value is None:
        return "–"
    mark = "" if value >= THRESHOLD else " ⚠️"
    return f"{value:.1f} %{mark}"


def main(path: str) -> None:
    packages: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            counts = packages[row["PACKAGE"]]
            counts[0] += int(row["LINE_COVERED"])
            counts[1] += int(row["LINE_MISSED"])
            counts[2] += int(row["BRANCH_COVERED"])
            counts[3] += int(row["BRANCH_MISSED"])

    total = [sum(values) for values in zip(*packages.values())] if packages else [0, 0, 0, 0]
    print("## Testabdeckung Backend (JaCoCo)\n")
    print(f"Zeilen gesamt: **{cell(percent(total[0], total[1]))}** · Zweige gesamt: **{cell(percent(total[2], total[3]))}**")
    print(f"(Grenzwert {THRESHOLD:.0f} % für Fachlogik und Agenten-Bausteine, bis Phase 3 nur gemeldet)\n")
    print("| Paket | Zeilen | Zweige |")
    print("|---|---|---|")
    for name in sorted(packages):
        line_covered, line_missed, branch_covered, branch_missed = packages[name]
        print(f"| `{name}` | {cell(percent(line_covered, line_missed))} | {cell(percent(branch_covered, branch_missed))} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "target/site/jacoco/jacoco.csv")
