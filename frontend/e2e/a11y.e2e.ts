import { expect, expectAccessible, test } from './fixtures';

// Der absichtliche Verstoß bliebe sonst für die automatische Prüfung nach dem Test stehen.
test.use({ a11yAfterEach: false });

test('axe lässt den Test bei einem Verstoß scheitern', async ({ page }) => {
  await page.goto('/welcome');
  await expectAccessible(page);

  await page.evaluate(() => {
    const image = document.createElement('img');
    image.src = '/icons/icon-192.png';
    document.querySelector('main')?.append(image);
  });
  await expect(expectAccessible(page)).rejects.toThrow(/image-alt/);
});
