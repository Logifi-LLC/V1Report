/**
 * Playwright: Pilot score widget (reader voting).
 * API responses are mocked so CI never needs Supabase.
 */
import { test, expect } from '@playwright/test';

const PILOT_SCORE_API = /\/api\/pilot-score\/?/;
const VOTE_API = /\/api\/vote\/?/;

test.describe('Pilot score widget', () => {
  test('hides when voting backend is unavailable', async ({ page }) => {
    await page.route(PILOT_SCORE_API, async (route) => {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: false,
          available: false,
          error: 'Pilot score voting is temporarily unavailable.',
        }),
      });
    });

    await page.goto('/');
    await page.waitForSelector('h2:has-text("Majors")', { timeout: 10000 });
    await expect(page.getByTestId('pilot-score-majors')).toHaveCount(0);
    await expect(page.getByTestId('pilot-score-regionals')).toHaveCount(0);
  });

  test('shows score and counts beside official gauges', async ({ page }) => {
    await page.route(PILOT_SCORE_API, async (route) => {
      const url = new URL(route.request().url());
      const gauge = url.searchParams.get('gauge');
      const official = gauge === 'majors' ? 67.4 : 14;
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: true,
          available: true,
          gauge,
          month_key: '2026-11',
          official_score: official,
          pilot_score: official,
          higher_votes: 2,
          lower_votes: 1,
          week_key: '2026-W48',
        }),
      });
    });

    await page.goto('/');
    await expect(page.getByTestId('pilot-score-majors')).toBeVisible();
    await expect(page.getByTestId('pilot-score-regionals')).toBeVisible();

    await expect(page.getByTestId('pilot-score-value-majors')).toHaveText(
      '67.4'
    );
    await expect(page.getByTestId('pilot-score-counts-majors')).toContainText(
      /Higher 2/
    );
    await expect(page.getByTestId('pilot-score-counts-majors')).toContainText(
      /Lower 1/
    );

    // Official gauge number is still present (not replaced).
    const bodyText = await page.locator('body').innerText();
    expect(bodyText).toMatch(/67\.4/);
    expect(bodyText).toContain(
      'Pilot score is reader sentiment, shown separately, not part of the official score.'
    );
    expect(bodyText).not.toContain('\u2014');
  });

  test('Higher vote updates pilot score via mocked API', async ({ page }) => {
    let voteCalls = 0;

    await page.route(PILOT_SCORE_API, async (route) => {
      const url = new URL(route.request().url());
      const gauge = url.searchParams.get('gauge');
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: true,
          available: true,
          gauge,
          month_key: '2026-11',
          official_score: 67.4,
          pilot_score: 67.4,
          higher_votes: 0,
          lower_votes: 0,
          week_key: '2026-W48',
        }),
      });
    });

    await page.route(VOTE_API, async (route) => {
      voteCalls += 1;
      const posted = route.request().postDataJSON();
      expect(posted.gauge).toBe('majors');
      expect(posted.direction).toBe('higher');
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: true,
          available: true,
          gauge: 'majors',
          month_key: '2026-11',
          official_score: 67.4,
          pilot_score: 67.9,
          higher_votes: 1,
          lower_votes: 0,
          week_key: '2026-W48',
          voted: 'higher',
        }),
      });
    });

    await page.goto('/');
    await expect(page.getByTestId('pilot-score-majors')).toBeVisible();
    await page.getByTestId('pilot-score-higher-majors').click();

    await expect(page.getByTestId('pilot-score-value-majors')).toHaveText(
      '67.9'
    );
    await expect(page.getByTestId('pilot-score-counts-majors')).toContainText(
      /Voted this week/
    );
    await expect(page.getByTestId('pilot-score-higher-majors')).toBeDisabled();
    expect(voteCalls).toBe(1);
  });
});
