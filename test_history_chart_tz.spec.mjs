/**
 * Timezone-safe history chart labels + no React hydration mismatches.
 * Runs under America/Indiana/Indianapolis and America/Los_Angeles via projects.
 * Also exercises 12M / 5Y / All range toggles.
 */
import { test, expect } from '@playwright/test';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const latest = JSON.parse(
  fs.readFileSync(path.join(__dirname, 'site/public/data/latest.json'), 'utf8')
);
const fullHistory =
  (latest.history && latest.history.length > 0
    ? latest.history.map((r) => ({ date: r.date, majors: r.majors, regionals: r.regionals }))
    : latest.history_12m) || [];

function utcMonthLabel(dateStr) {
  const m = String(dateStr).match(/^(\d{4})-(\d{2})/);
  if (!m) return dateStr;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, 1));
  return d.toLocaleDateString('en-US', {
    month: 'short',
    year: '2-digit',
    timeZone: 'UTC',
  });
}

function utcYearLabel(dateStr) {
  const m = String(dateStr).match(/^(\d{4})-(\d{2})/);
  if (!m) return dateStr;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, 1));
  return d.toLocaleDateString('en-US', {
    year: '2-digit',
    timeZone: 'UTC',
  });
}

function sliceForRange(data, range) {
  if (!data.length || range === 'All') return data;
  const monthsBack = range === '12M' ? 12 : 60;
  return data.slice(-monthsBack);
}

async function collectHydrationErrors(page) {
  const hydrationErrors = [];
  page.on('console', (msg) => {
    const text = msg.text();
    if (
      msg.type() === 'error' &&
      (/hydrat/i.test(text) ||
        /#418\b/.test(text) ||
        /#423\b/.test(text) ||
        /#425\b/.test(text) ||
        /did not match/i.test(text))
    ) {
      hydrationErrors.push(text);
    }
  });
  page.on('pageerror', (err) => {
    const text = String(err);
    if (/hydrat/i.test(text) || /#418|#423|#425/.test(text)) {
      hydrationErrors.push(text);
    }
  });
  return hydrationErrors;
}

test.describe('History chart timezone / hydration', () => {
  test('12M/5Y/All labels match UTC and no hydration errors', async ({
    page,
  }, testInfo) => {
    expect(fullHistory.length).toBeGreaterThan(12);
    const hydrationErrors = await collectHydrationErrors(page);

    await page.goto('/');
    await page.waitForSelector('h2:has-text("History")', { timeout: 15000 });
    await page.waitForTimeout(300);
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('[data-testid="chart-label-first"]', {
      timeout: 15000,
    });

    // Default 12M
    const slice12 = sliceForRange(fullHistory, '12M');
    const first12 = utcMonthLabel(slice12[0].date);
    const last12 = utcMonthLabel(slice12[slice12.length - 1].date);
    await expect(page.locator('button[data-range="12M"]')).toHaveAttribute(
      'aria-pressed',
      'true'
    );
    expect(
      (await page.locator('[data-testid="chart-label-first"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=12M first`
    ).toBe(first12);
    expect(
      (await page.locator('[data-testid="chart-label-last"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=12M last`
    ).toBe(last12);

    // 5Y
    await page.locator('button[data-range="5Y"]').click();
    await expect(page.locator('svg[data-range-active="5Y"]')).toBeVisible();
    const slice5 = sliceForRange(fullHistory, '5Y');
    expect(
      (await page.locator('[data-testid="chart-label-first"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=5Y first`
    ).toBe(utcMonthLabel(slice5[0].date));
    expect(
      (await page.locator('[data-testid="chart-label-last"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=5Y last`
    ).toBe(utcMonthLabel(slice5[slice5.length - 1].date));

    // All (year-only axis labels)
    await page.locator('button[data-range="All"]').click();
    await expect(page.locator('svg[data-range-active="All"]')).toBeVisible();
    expect(
      (await page.locator('[data-testid="chart-label-first"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=All first`
    ).toBe(utcYearLabel(fullHistory[0].date));
    expect(
      (await page.locator('[data-testid="chart-label-last"]').textContent())?.trim(),
      `tz=${testInfo.project.use.timezoneId} range=All last`
    ).toBe(utcYearLabel(fullHistory[fullHistory.length - 1].date));

    expect(hydrationErrors, hydrationErrors.join('\n')).toEqual([]);
  });
});
