/**
 * Playwright test: Verify gauge renders correctly with Logifi-feel dark theme.
 * Tests: Quicksand font, no em dash/emoji, title/labels visible, header link.
 */
import { test, expect } from '@playwright/test';

test.describe('Gauge Rendering with Guidance', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.waitForSelector('h2:has-text("Majors")', { timeout: 10000 });
  });

  test('Quicksand font is applied', async ({ page }) => {
    const fontFamily = await page.locator('body').evaluate(
      (el) => window.getComputedStyle(el).fontFamily
    );
    expect(fontFamily.toLowerCase()).toContain('quicksand');
  });

  test('Majors gauge renders with visible title and labels', async ({ page }) => {
    const title = page.locator('h2:has-text("Majors")').first();
    await expect(title).toBeVisible();

    const titleColor = await title.evaluate((el) => window.getComputedStyle(el).color);
    // Light ink on dark theme: rgb(243, 244, 246) or close
    const rgbMatch = titleColor.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    expect(rgbMatch).not.toBeNull();
    const [, r, g, b] = rgbMatch.map(Number);
    expect(r).toBeGreaterThan(200);
    expect(g).toBeGreaterThan(200);
    expect(b).toBeGreaterThan(200);

    const scoreText = await page.locator('text=/^\\d+$/').first().textContent();
    const score = parseInt(scoreText, 10);
    expect(score).toBeGreaterThanOrEqual(0);
    expect(score).toBeLessThanOrEqual(100);

    const iceLabel = page.locator('text=Ice Cold').first();
    await expect(iceLabel).toBeVisible();
    const iceBBox = await iceLabel.boundingBox();
    expect(iceBBox).not.toBeNull();
    expect(iceBBox.x).toBeGreaterThan(-10);

    const zoneLabels = ['Cold', 'Neutral', 'Warm', 'Hot'];
    for (const label of zoneLabels) {
      await expect(page.locator(`text=${label}`).first()).toBeVisible();
    }
  });

  test('Header link is correct and has no logo', async ({ page }) => {
    const logoImg = await page.locator('img[alt="Logifi"]').count();
    expect(logoImg).toBe(0);

    const logifiLink = page.locator('header a[href="https://www.logifi.io"]').first();
    await expect(logifiLink).toBeVisible();
    await expect(logifiLink).toHaveText('Brought to you by Logifi.io');
    await expect(logifiLink).toHaveAttribute('target', '_blank');
    await expect(logifiLink).toHaveAttribute('rel', 'noopener noreferrer');
  });

  test('No em dash or emoji characters in rendered page text', async ({ page }) => {
    const pageText = await page.locator('body').innerText();

    expect(pageText).not.toContain('\u2014'); // em dash
    expect(pageText).not.toContain('💰');
    expect(pageText).not.toContain('💼');
    expect(pageText).not.toContain('📋');
    expect(pageText).not.toContain('📅');

    // Broad emoji ranges commonly used in UI copy
    const emojiPattern =
      /[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]/u;
    expect(pageText).not.toMatch(emojiPattern);
  });

  test('Guidance tile renders approved Q3 guidance', async ({ page }) => {
    const guidanceSection = page.locator('text=Industry Guidance').locator('..');
    await expect(guidanceSection).toBeVisible();

    await expect(page.locator('text=/modest capacity growth/')).toBeVisible();

    const secLinks = page.locator('a[href*="sec.gov"]');
    const linkCount = await secLinks.count();
    expect(linkCount).toBeGreaterThanOrEqual(3);
  });

  test('Main page has data-as-of dates and no Republic disclosure', async ({ page }) => {
    await expect(page.getByText(/Majors data as of/)).toBeVisible();
    await expect(page.getByText(/Regional data as of/)).toBeVisible();
    const bodyText = await page.locator('body').innerText();
    expect(bodyText).not.toMatch(/flies for\s+Republic Airways/);
    expect(bodyText).not.toContain(
      'The person who built this meter, Derek Farmer, flies for Republic Airways.'
    );
  });

  test('Methodology page has plain Republic disclosure', async ({ page }) => {
    await page.goto('/methodology/');
    await expect(
      page.getByText('V1 Report is built by Derek Farmer, a Republic Airways pilot.')
    ).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Methodology' })).toBeVisible();
  });
});


