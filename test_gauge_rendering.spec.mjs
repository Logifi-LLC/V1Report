/**
 * Playwright test: Verify gauge renders correctly with Logifi-feel dark theme.
 * Tests: Quicksand font, no em dash/emoji, title/labels visible, header link,
 * no Republic employer disclosure anywhere on the site.
 */
import { test, expect } from '@playwright/test';

const DISCLOSURE_SNIPPETS = [
  'The person who built this meter, Derek Farmer, flies for Republic Airways.',
  'Derek Farmer (builder of this meter) flies for Republic Airways.',
  'V1 Report is built by Derek Farmer, a Republic Airways pilot.',
  'flies for Republic Airways',
];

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
    const rgbMatch = titleColor.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
    expect(rgbMatch).not.toBeNull();
    const [, r, g, b] = rgbMatch.map(Number);
    expect(r).toBeGreaterThan(200);
    expect(g).toBeGreaterThan(200);
    expect(b).toBeGreaterThan(200);

    const scoreText = await page.locator('text=/^\\d+(\\.\\d)?$/').first().textContent();
    const score = parseFloat(scoreText);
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

    const emojiPattern =
      /[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]/u;
    expect(pageText).not.toMatch(emojiPattern);
  });

  test('Guidance tile renders approved Q4 outlooks', async ({ page }) => {
    const guidanceHeading = page.getByRole('heading', { name: 'Industry Guidance' });
    await expect(guidanceHeading).toBeVisible();

    await expect(page.locator('text=/mean of derived midpoints/').first()).toBeVisible();
    await expect(page.locator('text=/Q4 2026/').first()).toBeVisible();

    const secLinks = page.locator('a[href*="sec.gov"]');
    const linkCount = await secLinks.count();
    expect(linkCount).toBeGreaterThanOrEqual(3);
  });

  test('Main page has score-month labels and no Republic disclosure', async ({ page }) => {
    await expect(page.getByText(/Majors employment trend:/).first()).toBeVisible();
    await expect(page.getByText(/Regional data as of/)).toBeVisible();
    await expect(page.getByTestId('majors-subreadings')).toBeVisible();
    await expect(page.getByTestId('majors-subreadings').getByText('Employment trend')).toBeVisible();
    await expect(page.getByTestId('majors-subreadings').getByText('Hiring pace')).toBeVisible();
    const bodyText = await page.locator('body').innerText();
    for (const snippet of DISCLOSURE_SNIPPETS) {
      expect(bodyText).not.toContain(snippet);
    }
  });

  test('Methodology page has no Republic disclosure', async ({ page }) => {
    await page.goto('/methodology/');
    await expect(page.getByRole('heading', { name: 'Methodology' })).toBeVisible();
    const bodyText = await page.locator('body').innerText();
    for (const snippet of DISCLOSURE_SNIPPETS) {
      expect(bodyText).not.toContain(snippet);
    }
    await expect(
      page.getByText(/Historical scores are recomputed with today's method/)
    ).toBeVisible();
    await expect(
      page.getByText(/Majors Part B history uses ALPA annual totals/)
    ).toBeVisible();
  });

  test('History range toggle updates chart', async ({ page }) => {
    const historyHeading = page.getByRole('heading', { name: 'History' });
    await expect(historyHeading).toBeVisible();

    const toggle12 = page.locator('button[data-range="12M"]');
    const toggle5y = page.locator('button[data-range="5Y"]');
    const toggleAll = page.locator('button[data-range="All"]');
    await expect(toggle12).toBeVisible();
    await expect(toggle5y).toBeVisible();
    await expect(toggleAll).toBeVisible();
    await expect(toggle12).toHaveAttribute('aria-pressed', 'true');

    await toggleAll.click();
    await expect(toggleAll).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('svg[data-range-active="All"]')).toBeVisible();

    await toggle5y.click();
    await expect(toggle5y).toHaveAttribute('aria-pressed', 'true');
    await expect(page.locator('svg[data-range-active="5Y"]')).toBeVisible();
  });

  test('All data table and CSV download link', async ({ page }) => {
    const section = page.getByTestId('all-data-section');
    await expect(section).toBeVisible();
    await expect(section.getByRole('heading', { name: 'All data' })).toBeVisible();

    const csvLink = page.getByTestId('history-csv-link');
    await expect(csvLink).toBeVisible();
    await expect(csvLink).toHaveAttribute('href', '/data/history.csv');

    const csvResponse = await page.request.get('/data/history.csv');
    expect(csvResponse.ok()).toBeTruthy();
    const csvText = await csvResponse.text();
    expect(csvText).toContain('month,majors_score,regionals_score');
    expect(csvText.split('\n').length).toBeGreaterThan(20);

    const tableToggle = page.getByTestId('all-data-toggle');
    await expect(tableToggle).toBeVisible();
    await tableToggle.click();
    await expect(page.locator('table')).toBeVisible();
    await expect(page.locator('table th', { hasText: 'Month' })).toBeVisible();
    await expect(page.locator('table th', { hasText: 'Majors' })).toBeVisible();
    await expect(page.locator('table th', { hasText: 'Regionals' })).toBeVisible();
    await expect(page.locator('table tbody tr').first()).toBeVisible();
  });
});
