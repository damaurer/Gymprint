import { expect, signedIn, test } from './fixtures';

const WIDTHS = [320, 390, 600, 900, 1200, 1440];

// Breitenprüfung (docs/04 §2): einmal je Breite genügt, die Geräteklassen decken die Projekte ab.
test.describe('Breiten', () => {
  test.skip(
    ({ browserName, isMobile }) => browserName !== 'chromium' || isMobile,
    'nur Desktop-Chromium',
  );

  for (const width of WIDTHS) {
    test(`${width} px ohne waagerechtes Scrollen`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      for (const path of ['/welcome', '/', '/settings']) {
        await page.goto(path);
        await expect(page.locator('h1')).toBeVisible();
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth,
        );
        expect(overflow, `${path} bei ${width} px`).toBeLessThanOrEqual(0);
      }
    });
  }
});

// Auf dem iPhone verschob das Scrollen der Seite die Bottom-Navigation; deshalb scrollt nur der Inhalt des Rahmens.
test.describe('Bottom-Navigation', () => {
  test.skip(({ isMobile }) => !isMobile, 'nur mit Bottom-Navigation');
  test.use(signedIn);

  test('bleibt beim Scrollen am unteren Rand', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 664 });
    await page.goto('/settings');
    const nav = page.getByRole('navigation');
    await expect(nav).toBeVisible();
    const column = page.locator('[data-gp-scroller]');
    const scroll = (top: number) =>
      column.evaluate((element, value) => {
        element.scrollTop = value;
        return element.scrollTop;
      }, top);
    await expect.poll(() => scroll(99_999)).toBeGreaterThan(200);
    const box = await nav.boundingBox();
    expect(Math.round((box?.y ?? 0) + (box?.height ?? 0))).toBe(664);
    // Das Dokument selbst lässt sich nicht verschieben
    expect(
      await page.evaluate(() => {
        window.scrollTo(0, 500);
        return [window.scrollY, document.documentElement.scrollHeight - window.innerHeight];
      }),
    ).toEqual([0, 0]);

    // Neue Seite beginnt oben, Zurück stellt den Stand wieder her
    await scroll(200);
    await nav.getByRole('link', { name: 'Pläne' }).click();
    await expect(page).toHaveURL(/\/plans$/);
    await expect.poll(() => column.evaluate((element) => element.scrollTop)).toBe(0);
    await page.goBack();
    await expect(page).toHaveURL(/\/settings$/);
    await expect.poll(() => column.evaluate((element) => element.scrollTop)).toBe(200);
  });
});
