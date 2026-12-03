import { type Seed, seed } from '../sessions';
import {
  abgeglichen,
  bibliothekLaden,
  expect,
  kameraBild,
  kameraVorspielen,
  kontrahentenEinschalten,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingStarten,
  verlaufZeigt,
} from './abnahme';

const BENCH = 'Bankdrücken LH';

/** Frühere Einheit mit 100 kg × 5 (Bestleistungen teilt die App erst ab zwei früheren Einheiten mit). */
function frueher(tage: number): Seed {
  return {
    id: crypto.randomUUID(),
    planName: 'Tag A · Push',
    startedAt: new Date(Date.now() - tage * 86_400_000).toISOString(),
    exercises: [
      {
        slug: 'ex-bench-press',
        name: BENCH,
        trackingType: 'reps_weight',
        sets: [{ weightKg: 100, reps: 5 }],
      },
    ],
  };
}

/**
 * Abnahmekriterium 29: Zwei Mitglieder verbinden sich, indem eines den QR-Code des anderen scannt und beide bestätigen.
 * Startet das eine ein Training, erhält das andere innerhalb weniger Sekunden eine Mitteilung mit Namen und
 * Trainingstag und antwortet mit einer vorgefertigten Reaktion, die beim ersten ankommt; ebenso eine neue Bestleistung.
 * Die Kamera liefert das Bildschirmfoto des QR-Codes; die Push-Mitteilung auf realen Telefonen ist Teil des manuellen
 * Protokolls.
 */
test('AK 29: Verbinden per QR, Mitteilung beim Start, Reaktion, Bestleistung', async ({
  browser,
}, info) => {
  test.setTimeout(300_000);
  const alex = (await neuePerson(browser, info)).page;
  const sam = (await neuePerson(browser, info)).page;
  await kameraVorspielen(sam);

  // Alex zeigt den QR-Code, Sam scannt ihn
  await kontrahentenEinschalten(alex);
  await kontrahentenEinschalten(sam);
  const qr = alex.getByRole('img', { name: 'QR-Code zum Verbinden' });
  await expect(qr).toBeVisible();
  await sam.getByRole('radio', { name: /Code scannen/ }).click();
  await sam.getByRole('button', { name: 'Kamera öffnen' }).click();
  await kameraBild(sam, await qr.screenshot());
  const blattA = alex.getByRole('dialog', { name: 'Verbinden' });
  const blattB = sam.getByRole('dialog', { name: 'Verbinden' });
  await expect(blattA).toContainText('Mit dir verbinden möchte');
  await blattB.getByRole('button', { name: 'Verbinden' }).click();
  await blattA.getByRole('button', { name: 'Verbinden' }).click();
  await expect(blattA.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
  await expect(blattB.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
  nachweis(info, 'Verbunden: Sam hat den QR-Code von Alex gescannt, beide haben bestätigt');

  // Alex startet ein Training
  await seed(alex, [frueher(9), frueher(5)]);
  await bibliothekLaden(alex);
  const plan = await planAnlegen(alex, [BENCH]);
  await abgeglichen(alex);
  const start = Date.now();
  await trainingStarten(alex, plan);
  await expect(alex.getByText('Deine Kontrahenten wissen Bescheid')).toBeVisible();
  await verlaufZeigt(sam, `hat ein Training gestartet: ${plan}`, 20_000);
  const sekunden = (Date.now() - start) / 1000;
  await expect(sam.getByTestId('rival-history')).toContainText('Alex');
  nachweis(info, `Mitteilung mit Name und Trainingstag nach ${sekunden.toFixed(1)} s bei Sam`);

  // Sam reagiert, die Reaktion kommt bei Alex an
  await sam.getByTestId('rival-react').first().click();
  const blatt = sam.getByRole('dialog', { name: 'Reaktion wählen' });
  await blatt.getByTestId('rival-reaction-option').filter({ hasText: 'Viel Erfolg!' }).click();
  await expect(blatt).toBeHidden();
  await abgeglichen(sam);
  await verlaufZeigt(alex, ': 🍀 Viel Erfolg!');
  nachweis(info, 'Vorgefertigte Reaktion „Viel Erfolg!“ kommt bei Alex an');

  // Neue Bestleistung
  await alex.goto('/workout');
  await alex
    .getByTestId('active-set')
    .getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' })
    .click();
  await alex.getByTestId('complete-set').click();
  await expect(alex.getByTestId('record-rivals')).toContainText(
    'Wird deinen Kontrahenten mitgeteilt',
  );
  await abgeglichen(alex);
  await verlaufZeigt(sam, `Neue Bestleistung: ${BENCH}`, 150_000);
  nachweis(info, 'Neue Bestleistung bei Sam mitgeteilt (nach dem Sammelfenster)');
});
