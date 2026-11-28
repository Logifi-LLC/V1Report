/**
 * Playwright verification script for gauge rendering fixes
 * Checks: (1) title color contrast, (2) label bounds, (3) tick angles, (4) header link
 */
import { chromium } from 'playwright';

const PREVIEW_URL = 'https://v1-report-git-cursor-v1-build-696b-derekfarms-projects.vercel.app/';

async function verify() {
  console.log('Starting Playwright verification...\n');
  
  const browser = await chromium.launch({ headless: true });
  
  const results = {
    desktop: { width: 1280, results: {} },
    mobile: { width: 390, results: {} }
  };
  
  for (const viewport of [results.desktop, results.mobile]) {
    console.log(`\n=== Testing at ${viewport.width}px width ===`);
    
    const context = await browser.newContext({
      viewport: { width: viewport.width, height: 1024 },
      userAgent: 'Mozilla/5.0 (Playwright Verification Bot)'
    });
    
    const page = await context.newPage();
    
    try {
      // Navigate with timeout
      await page.goto(PREVIEW_URL, { 
        waitUntil: 'networkidle',
        timeout: 60000 
      });
      
      console.log('✓ Page loaded');
      
      // (1) Check title color is dark (#111827 or similar dark gray)
      const titleHandle = await page.locator('h2:has-text("Majors")').first();
      const titleColor = await titleHandle.evaluate(el => {
        return window.getComputedStyle(el).color;
      });
      
      // Parse RGB
      const rgbMatch = titleColor.match(/rgb\((\d+),\s*(\d+),\s*(\d+)\)/);
      if (rgbMatch) {
        const [_, r, g, b] = rgbMatch.map(Number);
        const isDark = r < 50 && g < 50 && b < 50; // All components < 50 = dark
        viewport.results.titleColor = isDark ? 'PASS' : `FAIL (${titleColor})`;
        console.log(`  Title color: ${titleColor} - ${viewport.results.titleColor}`);
      } else {
        viewport.results.titleColor = `UNKNOWN (${titleColor})`;
        console.log(`  Title color: ${viewport.results.titleColor}`);
      }
      
      // (2) Check 'Ice Cold' label is not clipped
      const iceLabel = await page.locator('text[text-anchor="end"]:has-text("Ice Cold")').first();
      const iceBBox = await iceLabel.boundingBox();
      
      if (iceBBox) {
        const svgHandle = await page.locator('svg').first();
        const svgBBox = await svgHandle.boundingBox();
        
        const isFullyVisible = iceBBox.x >= svgBBox.x - 10; // Allow 10px tolerance
        viewport.results.iceClipping = isFullyVisible ? 'PASS' : `FAIL (x=${iceBBox.x.toFixed(1)}, svg.x=${svgBBox.x.toFixed(1)})`;
        console.log(`  Ice Cold clipping: ${viewport.results.iceClipping}`);
      } else {
        viewport.results.iceClipping = 'FAIL (label not found)';
        console.log(`  Ice Cold clipping: ${viewport.results.iceClipping}`);
      }
      
      // (3) Check tick angles (all should be in top semicircle)
      const ticks = await page.locator('svg line[stroke="#94a3b8"]').all();
      let tickAngles = [];
      
      for (const tick of ticks) {
        const x1 = await tick.getAttribute('x1');
        const y1 = await tick.getAttribute('y1');
        const x2 = await tick.getAttribute('x2');
        const y2 = await tick.getAttribute('y2');
        
        // Calculate angle from center (135, 125)
        const dx = parseFloat(x2) - 135;
        const dy = parseFloat(y2) - 125;
        const angle = Math.atan2(dy, dx) * 180 / Math.PI;
        
        tickAngles.push(angle.toFixed(1));
      }
      
      // All tick angles should be between -90° and +90° (top semicircle)
      const allValid = tickAngles.every(a => parseFloat(a) >= -90 && parseFloat(a) <= 90);
      viewport.results.tickAngles = allValid ? 'PASS' : `FAIL (angles: ${tickAngles.join(', ')})`;
      console.log(`  Tick angles: ${tickAngles.join(', ')} - ${viewport.results.tickAngles}`);
      
      // (4) Check header link to Logifi.io (no logo image)
      const logoImg = await page.locator('img[alt="Logifi"]').count();
      const logifiLink = await page.locator('a[href="https://www.logifi.io"]').first();
      const linkText = await logifiLink.textContent();
      const hasBlank = await logifiLink.getAttribute('target');
      const hasNoopener = await logifiLink.getAttribute('rel');
      
      const logoRemoved = logoImg === 0;
      const linkCorrect = linkText.includes('Logifi.io') && hasBlank === '_blank' && hasNoopener === 'noopener noreferrer';
      
      viewport.results.headerLink = (logoRemoved && linkCorrect) ? 'PASS' : `FAIL (logo=${logoImg}, text="${linkText}", target=${hasBlank})`;
      console.log(`  Header link: ${viewport.results.headerLink}`);
      
    } catch (err) {
      console.error(`  ERROR: ${err.message}`);
      viewport.results.error = err.message;
    }
    
    await context.close();
  }
  
  await browser.close();
  
  // Summary
  console.log('\n' + '='.repeat(60));
  console.log('VERIFICATION SUMMARY');
  console.log('='.repeat(60));
  
  for (const viewport of [results.desktop, results.mobile]) {
    console.log(`\n${viewport.width}px viewport:`);
    for (const [test, result] of Object.entries(viewport.results)) {
      const status = result.startsWith('PASS') ? '✓' : '✗';
      console.log(`  ${status} ${test}: ${result}`);
    }
  }
  
  // Exit code
  const allPassed = [results.desktop, results.mobile].every(vp => 
    Object.values(vp.results).every(r => r.startsWith('PASS'))
  );
  
  console.log('\n' + (allPassed ? '✓ ALL CHECKS PASSED' : '✗ SOME CHECKS FAILED'));
  
  process.exit(allPassed ? 0 : 1);
}

verify().catch(err => {
  console.error('Fatal error:', err);
  process.exit(1);
});
