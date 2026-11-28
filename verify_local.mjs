import { chromium } from 'playwright';

async function verify() {
  console.log('Verifying gauge fixes on http://localhost:3456\n');
  
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 1024 } });
  const page = await context.newPage();
  
  try {
    await page.goto('http://localhost:3456/', { waitUntil: 'domcontentloaded', timeout: 10000 });
    console.log('✓ Page loaded\n');
    
    // Wait for content
    await page.waitForSelector('h2', { timeout: 5000 });
    
    const html = await page.content();
    console.log('Page has', html.length, 'bytes of HTML\n');
    
    // (1) Title color
    const title = await page.$('h2:text("Majors")');
    if (title) {
      const color = await title.evaluate(el => window.getComputedStyle(el).color);
      console.log('(1) Title color:', color);
      
      const match = color.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
      if (match) {
        const [_, r, g, b] = match.map(Number);
        const isDark = r < 50 && g < 50 && b < 50;
        console.log('    Result:', isDark ? '✓ PASS (dark)' : `✗ FAIL (not dark: ${color})`);
      }
    } else {
      console.log('(1) Title: ✗ NOT FOUND');
    }
    
    // (2) Ice Cold label
    const svg = await page.$('svg');
    if (svg) {
      const viewBox = await svg.getAttribute('viewBox');
      console.log('\n(2) SVG viewBox:', viewBox);
      console.log('    Result:', viewBox.startsWith('-40') ? '✓ PASS (expanded)' : '✗ FAIL (not expanded)');
    }
    
    // (3) Tick count
    const ticks = await page.$$('svg line[stroke="#94a3b8"]');
    console.log('\n(3) Tick marks found:', ticks.length);
    console.log('    Result:', ticks.length === 6 ? '✓ PASS (6 ticks)' : `✗ FAIL (${ticks.length} ticks, expected 6)`);
    
    // (4) Header link
    const logoImg = await page.$('img[alt="Logifi"]');
    const link = await page.$('a[href="https://www.logifi.io"]');
    
    console.log('\n(4) Header:');
    console.log('    Logo image:', logoImg ? '✗ FAIL (still present)' : '✓ PASS (removed)');
    
    if (link) {
      const text = await link.textContent();
      const target = await link.getAttribute('target');
      console.log('    Link text:', text);
      console.log('    Link target:', target);
      console.log('    Result:', (text.includes('Logifi.io') && target === '_blank') ? '✓ PASS' : '✗ FAIL');
    }
    
  } catch (err) {
    console.error('ERROR:', err.message);
  }
  
  await browser.close();
}

verify();
