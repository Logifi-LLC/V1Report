/**
 * Playwright: email signup form states (success, invalid, missing config).
 * API responses are mocked so CI never talks to Resend or real subscribers.
 */
import { test, expect } from '@playwright/test';

const SUBSCRIBE_API = /\/api\/subscribe\/?$/;

test.describe('Email signup form', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await expect(page.getByTestId('email-signup')).toBeVisible();
  });

  test('shows privacy line and compact header signup', async ({ page }) => {
    const privacy = page.getByTestId('email-signup-privacy');
    await expect(privacy).toBeVisible();
    await expect(privacy).toHaveText(
      /One email a month when gauges update\. No spam\. Unsubscribe anytime\./
    );

    const header = page.locator('header');
    await expect(header.getByTestId('email-signup')).toBeVisible();
    await expect(
      header.locator('a[href="https://www.logifi.io"]')
    ).toHaveText('Brought to you by Logifi.io');

    const box = await header.getByTestId('email-signup').boundingBox();
    expect(box).not.toBeNull();
    // Stays in the top band of the page on desktop/mobile.
    expect(box.y).toBeLessThan(220);
  });

  test('invalid email shows server validation error', async ({ page }) => {
    let subscribeCalls = 0;
    await page.route(SUBSCRIBE_API, async (route) => {
      subscribeCalls += 1;
      const posted = route.request().postDataJSON();
      expect(posted.email).toBe('not-an-email');
      await route.fulfill({
        status: 400,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: false,
          error: 'Enter a valid email address.',
        }),
      });
    });

    await page.getByTestId('email-signup-input').fill('not-an-email');
    await page.getByTestId('email-signup-submit').click();

    const message = page.getByTestId('email-signup-message');
    await expect(message).toBeVisible();
    await expect(message).toContainText(/valid email/i);
    await expect(message).not.toContainText(/Check your email to confirm/i);
    expect(subscribeCalls).toBe(1);
  });

  test('success state after mocked subscribe', async ({ page }) => {
    await page.route(SUBSCRIBE_API, async (route) => {
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: true,
          message:
            'Check your email to confirm. One message a month, unsubscribe anytime.',
        }),
      });
    });

    await page.getByTestId('email-signup-input').fill('pilot@example.com');
    await page.getByTestId('email-signup-submit').click();

    const message = page.getByTestId('email-signup-message');
    await expect(message).toBeVisible();
    await expect(message).toContainText(/Check your email to confirm/i);
    await expect(page.getByTestId('email-signup-input')).toHaveValue('');
  });

  test('server-missing-config shows friendly error', async ({ page }) => {
    await page.route(SUBSCRIBE_API, async (route) => {
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          ok: false,
          error:
            'Email signup is temporarily unavailable. Try again later.',
        }),
      });
    });

    await page.getByTestId('email-signup-input').fill('pilot@example.com');
    await page.getByTestId('email-signup-submit').click();

    const message = page.getByTestId('email-signup-message');
    await expect(message).toBeVisible();
    await expect(message).toContainText(/temporarily unavailable/i);
  });

  test('no emojis or em dashes in signup copy', async ({ page }) => {
    const signup = page.getByTestId('email-signup');
    const text = await signup.innerText();
    expect(text).not.toContain('\u2014');
    expect(text).not.toMatch(
      /[\u{1F300}-\u{1F9FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]/u
    );
  });
});
