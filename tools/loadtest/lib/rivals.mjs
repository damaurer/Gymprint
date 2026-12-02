/**
 * Paare für den Kontrahenten-Test (#126, E-66): `hubs` Personen mit je `perHub` Kontrahenten (Höchstzahl 100), die
 * Gegenseiten gleichmäßig über die übrigen Konten verteilt. Jede Gegenseite zeigt für jede Verbindung einmal ihren
 * Code; höchstens 10 Anzeigen je Stunde (ADR 0089) reichen, solange keine mehr als 10 Verbindungen bekommt.
 *
 * @returns Liste von [Hub, Gegenseite] als Konto-Indizes
 */
export function rivalPairs(accounts, { hubs = 20, perHub = 100 } = {}) {
  const hubCount = Math.max(1, Math.min(hubs, Math.floor(accounts / 6)));
  const others = accounts - hubCount;
  if (others < 1) return [];
  const count = Math.min(perHub, others);
  const pairs = [];
  for (let hub = 0; hub < hubCount; hub++) {
    const offset = Math.floor((hub * others) / hubCount);
    for (let j = 0; j < count; j++) pairs.push([hub, hubCount + ((offset + j) % others)]);
  }
  return pairs;
}
