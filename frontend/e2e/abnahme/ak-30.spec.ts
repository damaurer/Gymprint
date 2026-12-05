import { enterCodeView, shownCode, typeCode } from '../rivals-helpers';
import {
  abgeglichen,
  api,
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

/**
 * Abnahmekriterium 30: Ohne Einwilligung weder QR-Code noch Scanner; ohne Geschlechtsangabe nur neutrale
 * Reaktionstexte; ein Bildschirmfoto des QR-Codes verbindet nicht; ein drittes Mitglied ohne Verbindung sieht nichts;
 * nach dem Beenden der Verbindung keine Mitteilungen mehr.
 */
test('AK 30: Einwilligung, neutrale Texte, Bildschirmfoto wertlos, Dritte sehen nichts, Beenden', async ({
  browser,
}, info) => {
  test.setTimeout(300_000);
  const alex = (await neuePerson(browser, info)).page;
  const sam = (await neuePerson(browser, info)).page;
  const dritte = (await neuePerson(browser, info)).page;

  // Ohne Einwilligung: kein QR-Code, kein Scanner
  await sam.goto('/rivals/connect');
  await expect(sam).toHaveURL(/\/rivals\/consent\?next=connect$/);
  await expect(sam.getByRole('img', { name: 'QR-Code zum Verbinden' })).toHaveCount(0);
  await expect(sam.getByRole('radio', { name: /Code scannen/ })).toHaveCount(0);
  expect((await api(sam, 'POST', '/api/rivals/pairing/displays')).status).not.toBe(200);
  nachweis(
    info,
    'Ohne Einwilligung weder QR-Code noch Scanner (auch der Server verweigert die Anzeige)',
  );

  // Bildschirmfoto des QR-Codes: nach Ablauf (15 s) wertlos
  await kontrahentenEinschalten(alex);
  const foto = await alex.getByRole('img', { name: 'QR-Code zum Verbinden' }).screenshot();
  await dritte.waitForTimeout(16_000);
  await kameraVorspielen(dritte);
  await kontrahentenEinschalten(dritte);
  await dritte.getByRole('radio', { name: /Code scannen/ }).click();
  await dritte.getByRole('button', { name: 'Kamera öffnen' }).click();
  await kameraBild(dritte, foto);
  const abgelaufen = dritte.getByRole('dialog', { name: 'Verbinden' });
  await expect(abgelaufen.getByRole('heading', { name: 'Code abgelaufen' })).toBeVisible({
    timeout: 20_000,
  });
  await expect(alex.getByRole('dialog', { name: 'Verbinden' })).toHaveCount(0);
  await abgelaufen.getByRole('button', { name: 'Schließen' }).click();
  nachweis(info, 'Bildschirmfoto des QR-Codes nach Ablauf: keine Verbindung');

  // Alex und Sam verbinden sich (Zahlencode), keiner hat ein Geschlecht im Profil
  await kontrahentenEinschalten(sam);
  await alex.goto('/rivals/connect');
  await enterCodeView(sam);
  await typeCode(sam, await shownCode(alex));
  const blattA = alex.getByRole('dialog', { name: 'Verbinden' });
  const blattB = sam.getByRole('dialog', { name: 'Verbinden' });
  await blattB.getByRole('button', { name: 'Verbinden' }).click();
  await blattA.getByRole('button', { name: 'Verbinden' }).click();
  await expect(blattA.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
  await bibliothekLaden(alex);
  const plan = await planAnlegen(alex, ['Bankdrücken']);
  await abgeglichen(alex);
  await trainingStarten(alex, plan);
  await verlaufZeigt(sam, `hat ein Training gestartet: ${plan}`);
  await sam.getByTestId('rival-react').first().click();
  const blatt = sam.getByRole('dialog', { name: 'Reaktion wählen' });
  const optionen = blatt.getByTestId('rival-reaction-option');
  await expect(optionen.nth(3)).toContainText('Hol dir den Sieg!');
  await expect(blatt).not.toContainText(/Kämpfer|Königin|König/);
  await optionen.nth(3).click();
  await abgeglichen(sam);
  await verlaufZeigt(alex, 'Hol dir den Sieg!');
  await expect(alex.getByTestId('rival-history')).not.toContainText(/Kämpfer/);
  nachweis(info, 'Ohne Geschlechtsangabe nur die neutrale Fassung „Hol dir den Sieg!“');

  // Dritte Person ohne Verbindung sieht nichts
  await dritte.goto('/rivals');
  await expect(dritte.locator('body')).not.toContainText(plan);
  await expect(dritte.getByTestId('rival-person')).toHaveCount(0);
  nachweis(info, 'Drittes Mitglied ohne Verbindung sieht von beiden nichts');

  // Verbindung beenden: danach keine Mitteilungen mehr
  await sam.goto('/rivals');
  await sam.getByTestId('rival-person').first().click();
  await sam.getByTestId('rival-overview-details').click();
  await expect(sam).toHaveURL(/\/rivals\/[0-9a-f-]{36}$/);
  await sam.getByRole('button', { name: 'Verbindung beenden' }).click();
  await sam
    .getByRole('dialog', { name: /beenden\?$/ })
    .getByTestId('rival-end-confirm')
    .click();
  await expect(sam).toHaveURL(/\/rivals$/);
  await expect(async () => {
    await sam.goto('/rivals');
    await expect(sam.getByTestId('rival-person')).toHaveCount(0, { timeout: 1_000 });
  }).toPass({ timeout: 30_000 });
  await alex.goto('/workout');
  await alex.getByTestId('workout-end').click();
  await alex
    .getByRole('dialog', { name: 'Training beenden?' })
    .getByRole('button', { name: 'Training speichern' })
    .click();
  const zweiterPlan = await planAnlegen(alex, ['Kniebeuge'], `Danach ${Date.now().toString(36)}`);
  await abgeglichen(alex);
  await trainingStarten(alex, zweiterPlan);
  await abgeglichen(alex);
  await sam.waitForTimeout(10_000);
  await sam.goto('/rivals');
  await expect(sam.locator('body')).not.toContainText(zweiterPlan);
  nachweis(
    info,
    'Nach dem Beenden keine Mitteilung mehr (neuer Trainingsstart von Alex kommt nicht an)',
  );
});
