#!/usr/bin/env python3
"""Take close-up screenshots of gauges to verify needle angle fix."""

from playwright.sync_api import sync_playwright

def take_gauge_closeups():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={'width': 1280, 'height': 1024})
        page = context.new_page()
        
        page.goto('http://localhost:3001')
        
        # Wait for gauges to render
        page.wait_for_selector('h2:has-text("US Airline Hiring: Majors")')
        
        # Take close-up of Majors gauge (score=17, should point left into Ice Cold zone)
        majors_gauge = page.locator('h2:has-text("US Airline Hiring: Majors")').locator('xpath=../..')
        majors_gauge.screenshot(path='/opt/cursor/artifacts/gauge_closeup_majors_desktop.png')
        print("✅ Majors gauge desktop (score=17, needle should point left)")
        
        # Take close-up of Regionals gauge (score=14, should point left into Ice Cold zone)
        regionals_gauge = page.locator('h2:has-text("US Airline Hiring: Regionals")').locator('xpath=../..')
        regionals_gauge.screenshot(path='/opt/cursor/artifacts/gauge_closeup_regionals_desktop.png')
        print("✅ Regionals gauge desktop (score=14, needle should point left)")
        
        # Mobile viewport
        page.set_viewport_size({'width': 375, 'height': 812})
        page.reload()
        page.wait_for_selector('h2:has-text("US Airline Hiring: Majors")')
        
        # Mobile close-ups
        majors_gauge.screenshot(path='/opt/cursor/artifacts/gauge_closeup_majors_mobile.png')
        print("✅ Majors gauge mobile")
        
        regionals_gauge.screenshot(path='/opt/cursor/artifacts/gauge_closeup_regionals_mobile.png')
        print("✅ Regionals gauge mobile")
        
        browser.close()
        print("\n✅ All gauge close-ups saved to /opt/cursor/artifacts/")

if __name__ == '__main__':
    take_gauge_closeups()
