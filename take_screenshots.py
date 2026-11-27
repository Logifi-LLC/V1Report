"""Take screenshots of the V1 Report dashboard."""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        
        # Desktop screenshot (1280px)
        desktop = await browser.new_context(viewport={'width': 1280, 'height': 1024})
        page_desktop = await desktop.new_page()
        await page_desktop.goto('http://localhost:3000')
        await page_desktop.wait_for_timeout(2000)
        await page_desktop.screenshot(path='/opt/cursor/artifacts/v1report-home-desktop-pass3.png', full_page=True)
        await desktop.close()
        print('✓ Desktop screenshot saved')
        
        # Mobile screenshot (390px)
        mobile = await browser.new_context(viewport={'width': 390, 'height': 844})
        page_mobile = await mobile.new_page()
        await page_mobile.goto('http://localhost:3000')
        await page_mobile.wait_for_timeout(2000)
        await page_mobile.screenshot(path='/opt/cursor/artifacts/v1report-home-mobile-pass3.png', full_page=True)
        await mobile.close()
        print('✓ Mobile screenshot saved')
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(main())
