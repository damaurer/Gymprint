#!/usr/bin/env python3
"""Fasst den Vitest-Abdeckungsbericht (json-summary) als Markdown-Tabelle je Ordner zusammen (#29, TNFA-07).

Aufruf: python3 tools/ci/frontend-coverage-summary.py frontend/coverage/gymprint/coverage-summary.json >> "$GITHUB_STEP_SUMMARY"
Der Grenzwert von 80 % wird bis Phase 3 nur gemeldet, nicht erzwungen (wie im Backend).
"""

import json
import posixpath
import sys
from collections import defaultdict

THRESHOLD = 80.0
MARKER = "/frontend/src/"


def percent(covered: int, total: int) -> float | None:
    return None if total == 0 else 100.0 * covered / total


def cell(value: float | None) -> str:
    if value is None:
        return "–"
    mark = "" if value >= THRESHOLD else " ⚠️"
    return f"{value:.1f} %{mark}"


def folder(path: str) -> str:
    """Ordner relativ zu frontend/src, z. B. app/features/workout."""
    relative = path.split(MARKER, 1)[1] if MARKER in path else path.lstrip("/")
    return posixpath.dirname(relative) or "."


def main(path: str) -> None:
    with open(path, encoding="utf-8") as file:
        report = json.load(file)

    # je Ordner: Zeilen abgedeckt/gesamt, Zweige abgedeckt/gesamt
    folders: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for name, metrics in report.items():
        if name == "total":
            continue
        counts = folders[folder(name)]
        counts[0] += metrics["lines"]["covered"]
        counts[1] += metrics["lines"]["total"]
        counts[2] += metrics["branches"]["covered"]
        counts[3] += metrics["branches"]["total"]

    total = report.get("total", {})
    lines = total.get("lines", {"covered": 0, "total": 0})
    branches = total.get("branches", {"covered": 0, "total": 0})
    print("## Testabdeckung Frontend (Vitest, V8)\n")
    print(
        f"Zeilen gesamt: **{cell(percent(lines['covered'], lines['total']))}** · "
        f"Zweige gesamt: **{cell(percent(branches['covered'], branches['total']))}**"
    )
    print(f"(Grenzwert {THRESHOLD:.0f} %, bis Phase 3 nur gemeldet)\n")
    print("| Ordner | Zeilen | Zweige |")
    print("|---|---|---|")
    for name in sorted(folders):
        line_covered, line_total, branch_covered, branch_total = folders[name]
        print(f"| `{name}` | {cell(percent(line_covered, line_total))} | {cell(percent(branch_covered, branch_total))} |")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "frontend/coverage/gymprint/coverage-summary.json")
