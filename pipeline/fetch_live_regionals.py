"""
Live regional recruiting page fetcher and extractor.
Fetches current pages from all 6 carriers, extracts bonuses/minimums/class dates.
"""
import asyncio
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import requests
from bs4 import BeautifulSoup


class LiveExtractionResult:
    """Result of live fetch and extraction."""
    
    def __init__(self, carrier: str, code: str):
        self.carrier = carrier
        self.code = code
        self.fetched_at = datetime.now().isoformat()
        self.fetch_success = False
        self.fetch_error: Optional[str] = None
        
        # Extracted data
        self.bonus: Optional[float] = None
        self.bonus_context: str = ''
        self.minimums: Dict[str, any] = {}
        self.minimums_text: str = ''
        self.class_dates: List[str] = []
        self.pay_rates: Dict[str, float] = {}
        
        # Metadata
        self.url: str = ''
        self.html_size: int = 0
        self.excerpts: List[str] = []
        self.confidence: str = 'low'
    
    def to_dict(self) -> dict:
        return {
            'carrier': self.carrier,
            'code': self.code,
            'fetched_at': self.fetched_at,
            'fetch_success': self.fetch_success,
            'fetch_error': self.fetch_error,
            'bonus': self.bonus,
            'bonus_context': self.bonus_context,
            'minimums': self.minimums,
            'minimums_text': self.minimums_text,
            'class_dates': self.class_dates,
            'pay_rates': self.pay_rates,
            'url': self.url,
            'html_size': self.html_size,
            'excerpts': self.excerpts,
            'confidence': self.confidence
        }


def extract_amounts(text: str) -> List[Tuple[float, str]]:
    """Extract dollar amounts with context."""
    text = text.replace('&nbsp;', ' ').replace('&#8217;', "'")
    amt_pattern = re.compile(r'\$\s?(\d{1,3}(?:\s?,\s?\d{3})+|\d+(?:\.\d+)?\s?[Kk])', re.IGNORECASE)
    
    results = []
    for m in amt_pattern.finditer(text):
        val_str = m.group(1).replace(' ', '').replace(',', '')
        if val_str[-1] in 'kK':
            value = float(val_str[:-1]) * 1000
        else:
            value = float(val_str)
        
        if not (5000 <= value <= 250000):
            continue
        
        ctx = text[max(0, m.start() - 60):m.end() + 60].lower()
        
        has_positive = bool(re.search(r'bonus|retention|incentive|sign', ctx))
        has_negative = bool(re.search(
            r'first year(?! bonus)|total compensation|combined|annual salary|per month|guarantee',
            ctx
        ))
        
        if has_positive and not has_negative:
            results.append((value, text[max(0, m.start() - 60):m.end() + 60]))
    
    return results


def extract_minimums(text: str) -> Dict[str, any]:
    """Extract hour/qualification minimums."""
    mins = {}
    
    # Total time
    tt_match = re.search(r'(\d{3,4})\s*(?:hours?|hrs?)\s*total', text, re.IGNORECASE)
    if tt_match:
        mins['total_time'] = int(tt_match.group(1))
    
    # Multi-engine
    me_match = re.search(r'(\d{2,4})\s*(?:hours?|hrs?).*multi', text, re.IGNORECASE)
    if me_match:
        mins['multi_engine'] = int(me_match.group(1))
    
    # ATP/R-ATP
    if re.search(r'r-atp|restricted atp', text, re.IGNORECASE):
        mins['certificate'] = 'R-ATP or ATP'
    elif re.search(r'\batp\b', text, re.IGNORECASE):
        mins['certificate'] = 'ATP'
    
    # First class medical
    if re.search(r'first[- ]class medical', text, re.IGNORECASE):
        mins['medical'] = 'First Class'
    
    return mins


def extract_class_dates(text: str) -> List[str]:
    """Extract class start dates (best effort)."""
    dates = []
    
    # Pattern: "Class starts January 15" or "Next class: Jan 15, 2027"
    patterns = [
        r'class.*?(?:starts?|begins?).*?(\w+\s+\d{1,2}(?:,\s*\d{4})?)',
        r'next class.*?(\w+\s+\d{1,2}(?:,\s*\d{4})?)',
        r'hiring.*?class.*?(\w+\s+\d{1,2}(?:,\s*\d{4})?)'
    ]
    
    for pattern in patterns:
        matches = re.finditer(pattern, text, re.IGNORECASE)
        for m in matches:
            date_str = m.group(1).strip()
            if len(date_str) > 5:  # Basic validation
                dates.append(date_str)
    
    return dates[:3]  # Limit to 3


async def fetch_playwright(url: str, timeout: int = 30000) -> Tuple[str, int]:
    """Fetch via Playwright."""
    from playwright.async_api import async_playwright
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent='V1Report/1.0 (Pilot Hiring Data; derek.farmer@logifi.io)',
            viewport={'width': 1280, 'height': 1024}
        )
        
        page = await context.new_page()
        await page.goto(url, wait_until='networkidle', timeout=timeout)
        html = await page.content()
        await browser.close()
        
        return html, len(html)


def fetch_http(url: str, timeout: int = 30) -> Tuple[str, int]:
    """Fetch via HTTP."""
    headers = {'User-Agent': 'V1Report/1.0 (Pilot Hiring Data; derek.farmer@logifi.io)'}
    r = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    r.raise_for_status()
    return r.text, len(r.text)


async def fetch_and_extract_carrier(carrier_key: str, config: dict) -> LiveExtractionResult:
    """Fetch and extract one carrier."""
    carrier_info = config[carrier_key]
    result = LiveExtractionResult(carrier_info['name'], carrier_info['code'])
    result.url = carrier_info['url']
    
    try:
        # Fetch
        if carrier_info.get('fetch_mode') == 'playwright':
            print(f"  Fetching {carrier_info['name']} via Playwright...")
            html, size = await fetch_playwright(result.url)
        else:
            print(f"  Fetching {carrier_info['name']} via HTTP...")
            html, size = fetch_http(result.url)
        
        result.html_size = size
        result.fetch_success = True
        
        # Respect crawl-delay
        crawl_delay = carrier_info.get('crawl_delay', 0)
        if crawl_delay > 0:
            print(f"    Respecting crawl-delay: {crawl_delay}s")
            time.sleep(crawl_delay)
        
        # Extract
        soup = BeautifulSoup(html, 'lxml')
        text = soup.get_text()
        
        # Bonuses
        amounts = extract_amounts(text)
        if amounts:
            result.bonus = max(a[0] for a in amounts)
            result.bonus_context = amounts[0][1]
            result.excerpts.append(f"Bonus: ${result.bonus:,.0f}")
            result.confidence = 'medium'
        
        # Minimums
        result.minimums = extract_minimums(text)
        if result.minimums:
            mins_parts = []
            if 'total_time' in result.minimums:
                mins_parts.append(f"{result.minimums['total_time']} TT")
            if 'multi_engine' in result.minimums:
                mins_parts.append(f"{result.minimums['multi_engine']} ME")
            if 'certificate' in result.minimums:
                mins_parts.append(result.minimums['certificate'])
            result.minimums_text = ', '.join(mins_parts)
            result.excerpts.append(f"Minimums: {result.minimums_text}")
        
        # Pay rates
        pay_pattern = re.compile(r'\$(\d+(?:\.\d{2})?)\s*/\s*(?:hr|hour)', re.IGNORECASE)
        for match in pay_pattern.finditer(text):
            rate = float(match.group(1))
            if 50 <= rate <= 300:  # Reasonable range
                context = text[max(0, match.start() - 40):match.end() + 20].lower()
                if 'first officer' in context or 'fo' in context:
                    result.pay_rates['first_officer'] = rate
                elif 'captain' in context:
                    result.pay_rates['captain'] = rate
        
        # Class dates
        result.class_dates = extract_class_dates(text)
        if result.class_dates:
            result.excerpts.append(f"Classes: {', '.join(result.class_dates[:2])}")
        
        if not result.excerpts:
            result.excerpts.append("No bonus/minimums/dates found")
            result.confidence = 'low'
        
        print(f"    ✓ Extracted: {len(result.excerpts)} items")
        
    except Exception as e:
        result.fetch_success = False
        result.fetch_error = f"{type(e).__name__}: {str(e)}"
        print(f"    ✗ Error: {result.fetch_error}")
    
    return result


async def fetch_all_carriers_live() -> Dict[str, LiveExtractionResult]:
    """Fetch all 6 carriers live."""
    # Configuration
    config = {
        'endeavor': {
            'name': 'Endeavor Air',
            'code': '9E',
            'url': 'https://www.endeavorair.com/careers/pilots/Pilot_Compensation.html',
            'fetch_mode': 'playwright',  # 403 on HTTP
            'crawl_delay': 0
        },
        'envoy': {
            'name': 'Envoy Air',
            'code': 'MQ',
            'url': 'https://www.envoyair.com/pilots',
            'fetch_mode': 'playwright',  # Akamai
            'crawl_delay': 0
        },
        'piedmont': {
            'name': 'Piedmont Airlines',
            'code': 'PT',
            'url': 'https://piedmont-airlines.com/pilots/',
            'fetch_mode': 'http',
            'crawl_delay': 10
        },
        'mesa': {
            'name': 'Mesa Airlines',
            'code': 'YV',
            'url': 'https://www.mesa-air.com/home-1',
            'fetch_mode': 'playwright',  # Squarespace
            'crawl_delay': 0
        },
        'psa': {
            'name': 'PSA Airlines',
            'code': 'OH',
            'url': 'https://psaairlines.com/first-officers/',
            'fetch_mode': 'playwright',  # Akamai
            'crawl_delay': 0
        },
        'republic': {
            'name': 'Republic Airways',
            'code': 'YX',
            'url': 'https://careers.rjet.com/airline-careers/pilot/',
            'fetch_mode': 'playwright',  # React
            'crawl_delay': 0
        }
    }
    
    print("Fetching live regional recruiting pages...")
    results = {}
    
    for carrier_key in config.keys():
        result = await fetch_and_extract_carrier(carrier_key, config)
        results[carrier_key] = result
        
        # Small delay between carriers to be polite
        await asyncio.sleep(2)
    
    return results


def save_live_results(results: Dict[str, LiveExtractionResult], output_path: Optional[Path] = None):
    """Save live extraction results to JSON."""
    if output_path is None:
        output_dir = Path(__file__).parent.parent / 'data' / 'snapshots'
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f'live_regionals_{datetime.now().strftime("%Y%m%d")}.json'
    
    data = {
        'generated_at': datetime.now().isoformat(),
        'carriers': {k: v.to_dict() for k, v in results.items()}
    }
    
    output_path.write_text(json.dumps(data, indent=2))
    print(f"\n✓ Saved to {output_path}")
    return output_path


if __name__ == '__main__':
    results = asyncio.run(fetch_all_carriers_live())
    
    print("\n=== Extraction Summary ===")
    success_count = sum(1 for r in results.values() if r.fetch_success)
    print(f"Fetched: {success_count}/{len(results)}")
    
    for key, result in results.items():
        status = "✓" if result.fetch_success else "✗"
        print(f"\n{status} {result.carrier} ({result.code})")
        if result.fetch_success:
            print(f"  Bonus: ${result.bonus:,.0f}" if result.bonus else "  Bonus: None")
            print(f"  Minimums: {result.minimums_text}" if result.minimums_text else "  Minimums: None")
            print(f"  Classes: {', '.join(result.class_dates)}" if result.class_dates else "  Classes: None")
        else:
            print(f"  Error: {result.fetch_error}")
    
    save_live_results(results)
