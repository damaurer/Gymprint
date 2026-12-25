# ADR 0002: Lieferkette des Frontends mit pnpm absichern

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #26 (Schritt 3 von 115), Epic #3 Fundament
- Anforderungen: TNFA-04 · E-09
- Bezug: ADR 0001 (Versionen), docs/02 §2 (Paketmanager Frontend), §6

## Kontext

docs/02 §2 verlangt für das Frontend ausschließlich pnpm mit gesperrter Lockdatei, freigegebenen Installationsskripten, einem Mindestalter für neue Versionen, strikter Auflösung, Audit im Build und Update-Vorschlägen mit Review. Nach #25 waren Lockdatei und exakte Versionen vorhanden; die Installationsskripte von `@parcel/watcher`, `esbuild`, `lmdb` und `msgpackr-extract` wurden nur stillschweigend ignoriert, und es gab weder Mindestalter noch Audit noch Update-Bot.

## Entscheidung

### pnpm-Version

pnpm **10.34.9**, die neueste Version der Reihe 10 (veröffentlicht am 25.10.2026). Festgeschrieben in `frontend/package.json` (`packageManager`, `engines.pnpm` `>=10.34.9 <11`) und `pom.xml` (`pnpm.version`). Lokal über Corepack (`corepack enable`), im Maven-Build über `install-node-and-pnpm`. pnpm 11 und 12 sind erschienen; der Wechsel auf eine neue Hauptversion ist eine eigene Entscheidung mit eigenem PR (Dependabot schlägt ihn nicht vor, `packageManager` pflegen wir von Hand).

### Einstellungen in `frontend/pnpm-workspace.yaml`

| Einstellung | Wert | Wirkung |
|---|---|---|
| `minimumReleaseAge` | `10080` (7 Tage) | Jüngere Versionen werden nicht aufgelöst (`ERR_PNPM_NO_MATURE_MATCHING_VERSION`). Die Lockdatei bleibt gültig; das Alter zählt bei jeder neuen Auflösung. |
| `strictDepBuilds` | `true` | Ein Paket mit Installationsskript, das in `allowBuilds` fehlt, bricht die Installation ab (`ERR_PNPM_IGNORED_BUILDS`). |
| `allowBuilds` | alle vier `false` | Siehe unten. |
| `blockExoticSubdeps` | `true` | Unterabhängigkeiten nur aus der Registry, nicht aus Git oder Tarball-URLs. |
| `trustPolicy` | `no-downgrade` | Eine Version mit schwächerem Herkunftsnachweis als ihre Vorgänger (z. B. ohne Trusted Publishing) wird abgelehnt. Typisches Zeichen gekaperter Konten. |
| `engineStrict` | `true` | `engines` (Node 24.21, pnpm 10.34.9) ist verbindlich. In `.npmrc` zusätzlich `engine-strict=true`. |
| `nodeLinker` | `isolated` | Strikte Auflösung über `node_modules/.pnpm` statt eines flachen `node_modules`. |
| `hoist` | `false` | Kein Hoisting, auch nicht in das verborgene `node_modules/.pnpm/node_modules` (pnpm hebt dort sonst mit `hoistPattern: *` alle Pakete an). Damit sieht jedes Paket nur seine deklarierten Abhängigkeiten. Angular braucht keine Ausnahme: Build, Lint, Tests und Playwright laufen ohne `hoistPattern` und `publicHoistPattern`. |

### Installationsskripte

| Paket | Entscheidung | Begründung |
|---|---|---|
| `esbuild` | abgelehnt | Das Skript prüft nur die Binärdatei; sie kommt über die optionale Abhängigkeit `@esbuild/<plattform>`. |
| `lmdb` | abgelehnt | Kompiliert nur als Rückfall; vorgebaute Binärdateien über `@lmdb/lmdb-<plattform>`. Wird vom Build-Cache der Angular CLI genutzt. |
| `msgpackr-extract` | abgelehnt | Wie `lmdb`, Binärdateien über `@msgpackr-extract/*`. |
| `@parcel/watcher` | abgelehnt | Wie `lmdb`, Binärdateien über `@parcel/watcher-<plattform>`. |

Build, Lint und Tests liefen schon unter #25 ohne diese Skripte. Ein neues Paket mit Skript wird im PR einzeln entschieden: `true` nur, wenn es ohne Skript nicht funktioniert und keine vorgebaute Variante gibt.

### Audit

`pnpm audit --audit-level=high` läuft im Maven-Build direkt nach `pnpm install` (Ausführung `pnpm-audit`) und bricht bei Funden der Stufe hoch oder kritisch ab. Ein Fund, der in Gymprint nachweislich nicht ausnutzbar ist, darf ausgenommen werden: als GHSA-Kennung unter `auditConfig.ignoreGhsas` in `frontend/pnpm-workspace.yaml`, mit einem Kommentar aus Begründung und Ablaufdatum (höchstens drei Monate). pnpm kennt kein Ablaufdatum; abgelaufene Ausnahmen entfernt der nächste PR, der das Frontend berührt. Stand 24.11.2026: keine Ausnahme nötig (ein Fund mittlerer Stufe).

Korrekturen in Unterabhängigkeiten, die der direkte Abhängige noch nicht übernommen hat, gehen über `overrides` in `frontend/pnpm-workspace.yaml`, mit Kommentar aus GHSA-Kennung, Pfad und Verträglichkeit des Bereichs. Stand 02.12.2026 (#126): `cross-spawn` 7.1.2 (kritisch, GHSA-ghv9-86vm-4v8m, Pfad `eslint > cross-spawn`, eslint verlangt `^7.0.6`); weil 7.1.2 jünger als 7 Tage war, steht sie bis 06.12.2026 in `minimumReleaseAgeExclude`. Die beiden mittleren Funde zu `minimatch` verschwanden mit typescript-eslint 8.74.0. `pnpm audit` meldet danach nichts mehr.

Das Audit braucht Netzzugriff auf die Registry; offline hilft `-Dskip.frontend`.

### Update-Vorschläge

Dependabot (`.github/dependabot.yml`) für `npm` (`/frontend`), `maven`, `github-actions` und `docker-compose` (Images in `compose.yaml`; ein Dockerfile gibt es nicht, das App-Image baut Jib in #27). Wöchentlich, `cooldown` 7 Tage, Minor und Patch je Ökosystem gruppiert, Major einzeln. Nichts wird automatisch zusammengeführt; das Review erzwingt der Branchschutz aus #24. Nach #24 bekommt jeder Eintrag `target-branch: develop`. Dependabot statt Renovate, weil es ohne zusätzliche App auskommt.

### Prüfung

`frontend/tools/check-pnpm-hardening.sh` belegt die Akzeptanzkriterien mit vier Negativtests in temporären Verzeichnissen: geänderte `package.json` ohne Lockdatei, Testpaket mit `postinstall`, 6 Tage altes Paket aus einer lokalen Test-Registry (jünger als 7 Tage, mit Gegenprobe an einer 30 Tage alten Version), `minimist@1.2.5` mit kritischer Lücke im Audit. Das Skript braucht Netzzugriff und läuft deshalb nicht in `./mvnw verify`, sondern von Hand und ab #29 in der CI.

## Folgen

- `pnpm add` kann für ein paar Tage nach einer Veröffentlichung scheitern. Das ist gewollt. Für einen dringenden Sicherheitsfix darf eine einzelne Version mit Begründung in `minimumReleaseAgeExclude` (z. B. `"paket@1.2.3"`) stehen und wird danach wieder entfernt.
- Angular 22.3.0 ist am 18.11.2026 erschienen und war bei Annahme dieser ADR jünger als 7 Tage. Die Lockdatei ist davon nicht betroffen; eine vollständige Neuauflösung gelingt seit dem 25.11.2026 (geprüft am 26.11.2026).
- Neue Pakete nur nach Prüfung von Lizenz, Pflegezustand und Größe und mit Begründung im PR (CLAUDE.md).
