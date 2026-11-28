/**
 * Timezone-safe history chart labels + no React hydration mismatches.
 * Runs under America/Indiana/Indianapolis and America/Los_Angeles via projects.
 */
import { test, expect } from '@playwright/test';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const latest = JSON.parse(
  fs.readFileSync(path.join(__dirname, 'site/public/data/latest.json'), 'utf8')
);
const history = latest.history_12m || [];
const firstDate = history[0]?.date;
const lastDate = history[history.length - 1]?.date;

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

test.describe('History chart timezone / hydration', () => {
  test('first/last labels match UTC month and no hydration errors', async ({
    page,
  }, testInfo) => {
    expect(history.length).toBeGreaterThan(2);
    const expectedFirst = utcMonthLabel(firstDate);
    const expectedLast = utcMonthLabel(lastDate);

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

    await page.goto('/');
    await page.waitForSelector('h2:has-text("12-Month History")', {
      timeout: 15000,
    });

    // Force a client re-render path by soft reload after first paint
    await page.waitForTimeout(300);
    await page.reload({ waitUntil: 'networkidle' });
    await page.waitForSelector('[data-testid="chart-label-first"]', {
      timeout: 15000,
    });

    const first = (await page.locator('[data-testid="chart-label-first"]').textContent())?.trim();
    const last = (await page.locator('[data-testid="chart-label-last"]').textContent())?.trim();

    expect(first, `tz=${testInfo.project.use.timezoneId}`).toBe(expectedFirst);
    expect(last, `tz=${testInfo.project.use.timezoneId}`).toBe(expectedLast);
    expect(hydrationErrors, hydrationErrors.join('\n')).toEqual([]);
  });
});
