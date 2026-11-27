"""
Regional airline recruiting page fetcher.
Supports HTTP and Playwright modes, respects crawl-delay and ToS restrictions.
"""
import requests
import time
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import hashlib


def load_sources_config(config_path: Optional[Path] = None) -> dict:
    """Load sources.yml configuration."""
    if config_path is None:
        config_path = Path(__file__).parent / 'sources.yml'
    
    return yaml.safe_load(config_path.read_text())


def fetch_http(url: str, user_agent: str, timeout: int = 30) -> Tuple[str, str]:
    """
    Fetch page via HTTP.
    
    Returns:
        Tuple of (html_content, final_url)
    """
    headers = {'User-Agent': user_agent}
    r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.text, r.url


async def fetch_playwright(url: str, timeout: int = 30000) -> Tuple[str, str, bytes]:
    """
    Fetch page via Playwright (browser automation).
    
    Returns:
        Tuple of (html_content, final_url, screenshot_png)
    """
    from playwright.async_api import async_playwright
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='V1Report/1.0 (Pilot Hiring Data; derek.farmer@logifi.io)',
            viewport={'width': 1280, 'height': 1024}
        )
        
        page = await context.new_page()
        
        # Navigate and wait for network idle
        await page.goto(url, wait_until='networkidle', timeout=timeout)
        
        # Get content and screenshot
        html = await page.content()
        final_url = page.url
        screenshot = await page.screenshot(full_page=True)
        
        await browser.close()
        
        return html, final_url, screenshot


def fetch_carrier(
    carrier_key: str,
    config: dict,
    output_dir: Path,
    playwright_available: bool = False,
    dry_run: bool = False
) -> Dict[str, Path]:
    """
    Fetch all URLs for a carrier and save snapshots.
    
    Args:
        carrier_key: Carrier key from sources.yml (e.g. 'endeavor')
        config: Loaded sources.yml config
        output_dir: Directory to save snapshots
        playwright_available: Whether Playwright is installed and usable
        dry_run: If True, log actions but don't actually fetch
    
    Returns:
        Dict mapping url_key to Path of saved HTML snapshot
    """
    carriers = config.get('carriers', {})
    if carrier_key not in carriers:
        raise ValueError(f"Unknown carrier: {carrier_key}")
    
    carrier = carriers[carrier_key]
    name = carrier['name']
    code = carrier['code']
    fetch_mode = carrier['fetch_mode']
    urls = carrier.get('urls', {})
    crawl_delay = carrier.get('crawl_delay', 0)
    
    print(f"\n=== Fetching {name} ({code}) ===")
    print(f"Mode: {fetch_mode}, URLs: {len(urls)}, Crawl-delay: {crawl_delay}s")
    
    if dry_run:
        print(f"DRY RUN: Would fetch {len(urls)} URLs")
        return {}
    
    # Create carrier snapshot directory
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    carrier_dir = output_dir / carrier_key / timestamp
    carrier_dir.mkdir(parents=True, exist_ok=True)
    
    results = {}
    user_agent = 'V1Report/1.0 (Pilot Hiring Data; derek.farmer@logifi.io)'
    
    for url_key, url in urls.items():
        print(f"  {url_key}: {url}")
        
        try:
            if fetch_mode == 'http':
                html, final_url = fetch_http(url, user_agent)
                screenshot = None
            
            elif fetch_mode == 'playwright':
                if not playwright_available:
                    raise RuntimeError("Playwright not available but required for this carrier")
                
                import asyncio
                html, final_url, screenshot = asyncio.run(fetch_playwright(url))
            
            else:
                raise ValueError(f"Unknown fetch_mode: {fetch_mode}")
            
            # Save HTML snapshot
            html_path = carrier_dir / f'{url_key}.html'
            html_path.write_text(html, encoding='utf-8')
            
            # Save metadata
            meta = {
                'carrier': name,
                'code': code,
                'url_key': url_key,
                'requested_url': url,
                'final_url': final_url,
                'fetched_at': datetime.now().isoformat(),
                'fetch_mode': fetch_mode,
                'html_path': str(html_path.relative_to(output_dir)),
                'html_size': len(html),
                'html_hash': hashlib.sha256(html.encode()).hexdigest()[:16]
            }
            
            # Save screenshot if available
            if screenshot:
                screenshot_path = carrier_dir / f'{url_key}.png'
                screenshot_path.write_bytes(screenshot)
                meta['screenshot_path'] = str(screenshot_path.relative_to(output_dir))
            
            meta_path = carrier_dir / f'{url_key}.meta.json'
            import json
            meta_path.write_text(json.dumps(meta, indent=2))
            
            results[url_key] = html_path
            
            print(f"    ✓ Saved {len(html)} bytes")
            
            # Respect crawl-delay between URLs
            if crawl_delay > 0 and url_key != list(urls.keys())[-1]:
                print(f"    Waiting {crawl_delay}s (crawl-delay)...")
                time.sleep(crawl_delay)
        
        except Exception as e:
            print(f"    ✗ Error: {e}")
            
            # Save error info
            error_path = carrier_dir / f'{url_key}.error.txt'
            error_path.write_text(f"{type(e).__name__}: {e}\n{datetime.now().isoformat()}")
    
    return results


def fetch_all_carriers(
    output_dir: Optional[Path] = None,
    carriers: Optional[List[str]] = None,
    playwright_available: bool = False,
    dry_run: bool = False
) -> Dict[str, Dict[str, Path]]:
    """
    Fetch all configured carriers.
    
    Args:
        output_dir: Base directory for snapshots (default: data/snapshots)
        carriers: List of carrier keys to fetch (default: all)
        playwright_available: Whether Playwright is available
        dry_run: If True, log actions but don't actually fetch
    
    Returns:
        Dict mapping carrier_key to dict of url_key: Path
    """
    if output_dir is None:
        output_dir = Path(__file__).parent.parent / 'data' / 'snapshots'
    output_dir.mkdir(parents=True, exist_ok=True)
    
    config = load_sources_config()
    
    if carriers is None:
        carriers = list(config.get('carriers', {}).keys())
    
    print(f"Fetching {len(carriers)} carriers: {', '.join(carriers)}")
    if dry_run:
        print("DRY RUN MODE - no actual fetches will occur")
    
    results = {}
    
    for carrier_key in carriers:
        try:
            results[carrier_key] = fetch_carrier(
                carrier_key,
                config,
                output_dir,
                playwright_available=playwright_available,
                dry_run=dry_run
            )
        except Exception as e:
            print(f"ERROR fetching {carrier_key}: {e}")
            results[carrier_key] = {}
    
    return results


if __name__ == '__main__':
    import sys
    import argparse
    
    parser = argparse.ArgumentParser(description='Fetch regional airline recruiting pages')
    parser.add_argument('--carriers', nargs='+', help='Carrier keys to fetch (default: all)')
    parser.add_argument('--output', type=Path, help='Output directory')
    parser.add_argument('--dry-run', action='store_true', help='Dry run mode')
    parser.add_argument('--playwright', action='store_true', help='Playwright is available')
    
    args = parser.parse_args()
    
    results = fetch_all_carriers(
        output_dir=args.output,
        carriers=args.carriers,
        playwright_available=args.playwright,
        dry_run=args.dry_run
    )
    
    print(f"\n=== Fetch Summary ===")
    for carrier, urls in results.items():
        print(f"{carrier}: {len(urls)} URLs fetched")
