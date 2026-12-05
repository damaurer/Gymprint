import { nachweis, test } from './abnahme';

/**
 * Abnahmekriterium 13 (Ausbaustufe 2): Ein Hersteller ändert in seinen Daten den Gewichtsbereich eines Modells. Nach der
 * nächsten regelmäßigen Abfrage zeigen alle Geräte mit diesem Modell den neuen Bereich, außer jenen mit bewusst
 * abweichenden Werten.
 *
 * Nachweis mit der Beispieldatei `docs/hersteller/beispiel/beispielwerk-produktliste.csv` und fester Uhr in
 * `ManufacturerSyncIT` (ADR 0105): Quelle anlegen, Probelauf, aktivieren, zwei Gyms mit der Beinpresse (eines mit
 * eigenem Höchstgewicht), geänderte Datei hochladen, Uhr bis zum nächsten Termin vorstellen, regulärer Lauf. Ein
 * Browser-Ablauf bräuchte das Konto `admin` mit zweitem Faktor und eine Uhr, die der Browser nicht stellen kann; die
 * Oberfläche der Administration prüft `admin-manufacturer-sources.e2e.ts`, „Herstellerdaten, Stand …“ am Gerät
 * `equipment-edit.spec.ts`.
 */
test('AK 13: Neuer Gewichtsbereich des Herstellers erreicht alle Geräte außer abweichenden', async ({
  kiModus,
}, info) => {
  nachweis(info, `Lauf: ${kiModus}`);
  nachweis(
    info,
    'Regulärer Lauf mit fester Uhr und Beispieldatei: ManufacturerSyncIT (AK 13, theNextRegularRunPassesNewWeightsToAllEquipmentExceptCustomValues)',
  );
  test.skip(true, 'Nachweis über ManufacturerSyncIT im nächtlichen Lauf');
});
