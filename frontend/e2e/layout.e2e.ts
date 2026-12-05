import { expect, test } from './fixtures';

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
