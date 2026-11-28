import { chromium } from 'playwright';

async function verify() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 1024 } });
  const page = await context.newPage();
  
  await page.goto('http://localhost:3456/', { waitUntil: 'domcontentloaded', timeout: 10000 });
  
  const ticks = await page.$$('svg line[stroke="#94a3b8"]');
  console.log(`Found ${ticks.length} ticks total\n`);
  
  let belowArc = 0;
  
  for (let i = 0; i < ticks.length; i++) {
    const tick = ticks[i];
    const x1 = parseFloat(await tick.getAttribute('x1'));
    const y1 = parseFloat(await tick.getAttribute('y1'));
    const x2 = parseFloat(await tick.getAttribute('x2'));
    const y2 = parseFloat(await tick.getAttribute('y2'));
    
    // Calculate angle from center (135, 125)
    const dx2 = x2 - 135;
    const dy2 = y2 - 125;
    const angle = Math.atan2(dy2, dx2) * 180 / Math.PI;
    
    // Check if below horizontal (angle > 0 in standard coords means below)
    const isBelow = dy2 > 0; // y increases downward in SVG
    
    if (isBelow) {
      belowArc++;
      console.log(`Tick ${i}: angle=${angle.toFixed(1)}° y2=${y2.toFixed(1)} ✗ BELOW ARC`);
    } else {
      console.log(`Tick ${i}: angle=${angle.toFixed(1)}° y2=${y2.toFixed(1)} ✓`);
    }
  }
  
  console.log(`\nResult: ${belowArc === 0 ? '✓ PASS' : `✗ FAIL (${belowArc} ticks below arc)`}`);
  
  await browser.close();
}

verify();
