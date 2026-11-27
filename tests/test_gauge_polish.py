#!/usr/bin/env python3
"""Take polished gauge screenshots - close-ups + full page."""

from playwright.sync_api import sync_playwright
import time

def take_gauge_screenshots():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        
        # Desktop viewport
        context = browser.new_context(viewport={'width': 1280, 'height': 1024})
        page = context.new_page()
        page.goto('http://localhost:3001', wait_until='networkidle')
        time.sleep(2)  # Let animations settle
        
        # Full desktop page
        page.screenshot(path='/opt/cursor/artifacts/gauge_polish_desktop_full.png', full_page=True)
        print("✅ Desktop full page")
        
        # Close-up of Majors gauge
        majors = page.locator('h2:has-text("Majors")').locator('xpath=../..')
        majors.screenshot(path='/opt/cursor/artifacts/gauge_polish_majors_closeup.png')
        print("✅ Majors gauge close-up")
        
        # Close-up of Regionals gauge
        regionals = page.locator('h2:has-text("Entry-Level / Regionals")').locator('xpath=../..')
        regionals.screenshot(path='/opt/cursor/artifacts/gauge_polish_regionals_closeup.png')
        print("✅ Regionals gauge close-up")
        
        context.close()
        
        # Mobile viewport
        context = browser.new_context(viewport={'width': 375, 'height': 812})
        page = context.new_page()
        page.goto('http://localhost:3001', wait_until='networkidle')
        time.sleep(2)
        
        # Full mobile page
        page.screenshot(path='/opt/cursor/artifacts/gauge_polish_mobile_full.png', full_page=True)
        print("✅ Mobile full page")
        
        context.close()
        browser.close()
        
        print("\n✅ All polished gauge screenshots saved to /opt/cursor/artifacts/")

if __name__ == '__main__':
    take_gauge_screenshots()
