/**
 * Playwright test: Verify gauge renders correctly with guidance component active.
 * Tests: title visible, labels not clipped, no emojis, score displays.
 */
import { test, expect } from '@playwright/test';

test.describe('Gauge Rendering with Guidance', () => {
  test('Majors gauge renders with correct score', async ({ page }) => {
    await page.goto('http://localhost:3000/');
    
    // Wait for page to load
    await page.waitForSelector('h2:has-text("Majors")', { timeout: 10000 });
    
    // Check title is visible and dark colored
    const title = page.locator('h2:has-text("Majors")').first();
    await expect(title).toBeVisible();
    
    const titleColor = await title.evaluate(el => window.getComputedStyle(el).color);
    // Should be dark (rgb values < 50)
    expect(titleColor).toContain('rgb(17, 24, 39)');
    
    // Check score displays (should be 18.2 with guidance)
    const scoreText = await page.locator('text=/^\\d+$/').first().textContent();
    const score = parseInt(scoreText);
    expect(score).toBeGreaterThanOrEqual(17);
    expect(score).toBeLessThanOrEqual(20);
    
    // Check Ice Cold label is not clipped
    const iceLabel = page.locator('text=Ice Cold').first();
    const iceBBox = await iceLabel.boundingBox();
    expect(iceBBox).not.toBeNull();
    expect(iceBBox.x).toBeGreaterThan(-10); // Not clipped off left edge
    
    // Verify no emojis in carrier details
    const pageText = await page.textContent('body');
    expect(pageText).not.toContain('💰');
    expect(pageText).not.toContain('💼');
    expect(pageText).not.toContain('📋');
    expect(pageText).not.toContain('📅');
  });
  
  test('Guidance tile renders approved Q3 guidance', async ({ page }) => {
    await page.goto('http://localhost:3000/');
    
    // Check guidance tile shows approved guidance
    const guidanceSection = page.locator('text=Industry Guidance').locator('..');
    await expect(guidanceSection).toBeVisible();
    
    // Should contain summary text
    await expect(page.locator('text=/modest capacity growth/')).toBeVisible();
    
    // Should have source links to SEC
    const secLinks = page.locator('a[href*="sec.gov"]');
    const linkCount = await secLinks.count();
    expect(linkCount).toBeGreaterThanOrEqual(3); // Delta, Alaska, Southwest
  });
});
