import { chromium } from 'playwright';
import * as path from 'path';

async function takeGaugeCloseups() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 1024 }
  });
  const page = await context.newPage();
  
  await page.goto('http://localhost:3000');
  
  // Wait for gauges to render
  await page.waitForSelector('h2:has-text("US Airline Hiring: Majors")');
  
  // Take close-up of Majors gauge (score=17, should point left)
  const majorsGauge = page.locator('h2:has-text("US Airline Hiring: Majors")').locator('xpath=../..');
  await majorsGauge.screenshot({
    path: '/opt/cursor/artifacts/gauge_closeup_majors_desktop.png'
  });
  
  // Take close-up of Regionals gauge (score=14, should point left)
  const regionalsGauge = page.locator('h2:has-text("US Airline Hiring: Regionals")').locator('xpath=../..');
  await regionalsGauge.screenshot({
    path: '/opt/cursor/artifacts/gauge_closeup_regionals_desktop.png'
  });
  
  // Mobile viewport
  await page.setViewportSize({ width: 375, height: 812 });
  await page.reload();
  await page.waitForSelector('h2:has-text("US Airline Hiring: Majors")');
  
  // Mobile close-ups
  await majorsGauge.screenshot({
    path: '/opt/cursor/artifacts/gauge_closeup_majors_mobile.png'
  });
  
  await regionalsGauge.screenshot({
    path: '/opt/cursor/artifacts/gauge_closeup_regionals_mobile.png'
  });
  
  await browser.close();
  console.log('✅ Gauge close-ups saved to /opt/cursor/artifacts/');
}

takeGaugeCloseups().catch(console.error);
