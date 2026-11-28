const playwright = require('playwright');

(async () => {
  const browser = await playwright.chromium.launch();
  
  // Desktop screenshot
  const desktopContext = await browser.newContext({
    viewport: { width: 1280, height: 1024 }
  });
  const desktopPage = await desktopContext.newPage();
  await desktopPage.goto('http://localhost:3000');
  await desktopPage.waitForTimeout(2000);
  await desktopPage.screenshot({ 
    path: '/opt/cursor/artifacts/v1report-home-desktop-pass3.png',
    fullPage: true
  });
  await desktopContext.close();
  console.log('✓ Desktop screenshot saved');
  
  // Mobile screenshot
  const mobileContext = await browser.newContext({
    viewport: { width: 390, height: 844 }
  });
  const mobilePage = await mobileContext.newPage();
  await mobilePage.goto('http://localhost:3000');
  await mobilePage.waitForTimeout(2000);
  await mobilePage.screenshot({ 
    path: '/opt/cursor/artifacts/v1report-home-mobile-pass3.png',
    fullPage: true
  });
  await mobileContext.close();
  console.log('✓ Mobile screenshot saved');
  
  await browser.close();
})();
