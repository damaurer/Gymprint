import { expect, signInOtherPerson, test, waitForServiceWorker } from './fixtures';
import { createPlan, fakeRecognition, installPackage, say, storedInputs } from './voice-helpers';

/**
 * Training nur per Sprache (#74, Abnahmekriterium 17, docs/02 §4.3a Qualitätssicherung): Eine Fake-Erkennung ersetzt
 * Sprach-Worker, Mikrofon und AudioWorklet und spielt erkannte Texte ein; ausgewertet wird wie mit dem echten Modell
 * (Vorfilter, Grundbefehle, Plausibilität, Ausführung). Das Training läuft im Flugmodus mit 5 Übungen und 15 Sätzen,
 * gemessen wird die Zeit vom Text bis zur Bestätigung (TNFA-00: unter 1,5 s ohne Verbindung).
 */

test.describe('Grundbefehle per Sprache (#74)', { tag: '@zeitkritisch' }, () => {
  test('erfasst ein Training mit 5 Übungen und 15 Sätzen im Flugmodus nur per Sprache', async ({
    browser,
  }) => {
    test.slow();
    const { context, page } = await signInOtherPerson(browser);
    await fakeRecognition(page);
    await page.reload();
    await waitForServiceWorker(page);
    await installPackage(page);
    const plan = await createPlan(page, [
      'Kniebeuge',
      'Bankdrücken',
      'Rudern',
      'Beinpresse',
      'Bizepscurl',
    ]);

    // Ab hier ohne Netz (Flugmodus)
    await context.setOffline(true);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByTestId('voice-mic')).toContainText('hört zu');
    await expect(page.getByTestId('voice-note')).toHaveText('Nur Grundbefehle');
    const progress = page.getByRole('progressbar', { name: 'Fortschritt' });
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');
    const band = page.getByTestId('confirm-band');
    const times: number[] = [];

    // Erster Satz: falsch verstanden („800 Kilo“) → Rückfrage, „Ja“ speichert, „Rückgängig“ korrigiert
    await say(page, 'Satz fertig, 800 Kilo, 8');
    await expect(band).toContainText('800 kg?');
    await expect(page.getByRole('button', { name: 'Ja' })).toBeVisible();
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');
    await say(page, 'Ja');
    await expect(band).toContainText('Satz 1 · 800 kg × 8');
    await expect(progress).toHaveAttribute('aria-valuetext', '1 von 15 Sätzen');
    await say(page, 'Rückgängig');
    await expect(band).toContainText('Rückgängig gemacht');
    await expect(progress).toHaveAttribute('aria-valuetext', '0 von 15 Sätzen');

    // Gespräche verwirft schon der Vorfilter, ohne Anzeige
    await page.evaluate(() =>
      (window as unknown as { gpSay: (text: string) => void }).gpSay('Kannst du mal kurz helfen?'),
    );
    await expect(page.getByTestId('voice-text')).not.toContainText('helfen');

    // Nicht Verstandenes: Hinweis mit Befehlsübersicht, nichts gespeichert
    await say(page, 'Das war ein schwerer Satz');
    await expect(band).toContainText('Nicht verstanden');
    await expect(band.getByRole('button', { name: 'Befehle' })).toBeVisible();

    const commands = [
      'Satz fertig',
      'Acht Wiederholungen',
      'Fertig',
      'Wie geplant',
      'Plus zweieinhalb',
      'Satz fertig',
    ];
    for (let set = 1; set <= 15; set++) {
      // Werte ändern und abschließen im Wechsel; die Pause wird per Sprache übersprungen
      const command = commands[(set - 1) % commands.length]!;
      if (command === 'Acht Wiederholungen' || command === 'Plus zweieinhalb') {
        await say(page, command);
        // Abseits der Gewichtsschritte des Geräts (z. B. Kurzhanteln in 2 kg) fragt die App nach
        if ((await band.textContent())?.includes('?')) await say(page, 'Ja');
        await expect(band).toContainText('Jetzt:');
        times.push(await say(page, 'Fertig'));
      } else {
        times.push(await say(page, command));
      }
      await expect(progress).toHaveAttribute('aria-valuetext', `${set} von 15 Sätzen`);
      await expect(band).toContainText(/Satz \d · /);
      if (set < 15 && (await page.getByTestId('rest-skip').count()) > 0) {
        await say(page, 'Pause überspringen');
        await expect(band).toContainText('Pause übersprungen');
      }
    }
    expect(Math.max(...times)).toBeLessThan(1500);
    test.info().annotations.push({
      type: 'Sprechende bis Bestätigung',
      description: `max. ${Math.round(Math.max(...times))} ms, Mittel ${Math.round(times.reduce((a, b) => a + b, 0) / times.length)} ms`,
    });
    const inputs = await storedInputs(page);
    expect(inputs).toHaveLength(15);
    expect(new Set(inputs)).toEqual(new Set(['voice']));

    // Beenden fragt immer nach (FA-VOICE-02)
    await say(page, 'Training beenden');
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await expect(sheet).toBeVisible();
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('result-sets')).toHaveText('15');
    await context.close();
  });
});
