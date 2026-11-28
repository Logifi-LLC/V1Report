"""
Live regional recruiting page fetcher v3.
Rigorous extraction with HTML+PNG snapshots, bonus classification, failure detection.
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


class BonusExtraction:
    """Classified bonus extraction."""
    def __init__(self, amount: float, bonus_type: str, context: str):
        self.amount = amount
        self.bonus_type = bonus_type  # 'fo_sign_on', 'cadet', 'dec_captain', 'retention', 'unknown'
        self.context = context


class LiveExtractionResult:
    """Result of live fetch and extraction with rigorous failure detection."""
    
    def __init__(self, carrier: str, code: str):
        self.carrier = carrier
        self.code = code
        self.fetched_at = datetime.now().isoformat()
        self.fetch_success = False
        self.fetch_blocked = False
        self.extraction_success = False
        self.fetch_error: Optional[str] = None
        
        # Extracted data
        self.bonuses: List[BonusExtraction] = []
        self.fo_sign_on_bonus: Optional[float] = None  # Primary for scoring
        self.cadet_bonus: Optional[float] = None
        self.dec_captain_bonus: Optional[float] = None
        self.minimums: Dict[str, any] = {}
        self.minimums_text: str = ''
        self.class_dates: List[str] = []
        self.pay_rates: Dict[str, float] = {}
        
        # Metadata
        self.url: str = ''
        self.html_size: int = 0
        self.html_path: Optional[str] = None
        self.screenshot_path: Optional[str] = None
        self.excerpts: List[str] = []
        self.confidence: str = 'failed'
        self.failure_reason: Optional[str] = None
        self.last_good_live: Optional[dict] = None
    
    def to_dict(self) -> dict:
        return {
            'carrier': self.carrier,
            'code': self.code,
            'fetched_at': self.fetched_at,
            'fetch_success': self.fetch_success,
            'fetch_blocked': self.fetch_blocked,
            'extraction_success': self.extraction_success,
            'fetch_error': self.fetch_error,
            'failure_reason': self.failure_reason,
            'fo_sign_on_bonus': self.fo_sign_on_bonus,
            'cadet_bonus': self.cadet_bonus,
            'dec_captain_bonus': self.dec_captain_bonus,
            'bonuses': [{'amount': b.amount, 'type': b.bonus_type, 'context': b.context[:100]} for b in self.bonuses],
            'minimums': self.minimums,
            'minimums_text': self.minimums_text,
            'class_dates': self.class_dates,
            'pay_rates': self.pay_rates,
            'url': self.url,
            'html_size': self.html_size,
            'html_path': self.html_path,
            'screenshot_path': self.screenshot_path,
            'excerpts': self.excerpts,
            'confidence': self.confidence,
            'last_good_live': self.last_good_live,
        }


def detect_bot_challenge(html: str, text: str) -> bool:
    """Detect if page is a bot challenge/block page - judge by expected content presence."""
    lower_text = text.lower()

    # Hard block markers always win (Akamai often echoes the request URL, which
    # can contain the word "pilot" and falsely look like recruiting content).
    hard_blocks = (
        'access denied',
        'just a moment',
        'checking your browser',
        'ddos protection',
        'errors.edgesuite.net',
        'permission to access',
    )
    if any(b in lower_text for b in hard_blocks):
        return True
    if len(html) < 1000 and 'pilot jobs' not in lower_text and 'first officer' not in lower_text:
        return True

    # Check for actual pilot/aviation content beyond a URL echo
    pilot_indicators = [
        'pilot jobs', 'captain', 'first officer', 'aviation',
        'airline careers', 'flight training', 'sign-on', 'hiring'
    ]
    has_pilot_content = any(ind in lower_text for ind in pilot_indicators)
    if not has_pilot_content and len(html) < 5000:
        # Small page without recruiting substance
        if 'you don\'t have permission' in lower_text or 'reference #' in lower_text:
            return True

    return False


def classify_bonus(amount: float, context: str, full_text: str = '') -> str:
    """Classify bonus type from context."""
    ctx_lower = context.lower()
    full_lower = full_text.lower()
    
    # Check wider context for DEC indicators
    wide_context = ctx_lower + ' ' + full_lower
    
    # DEC captain - check for explicit terms (even partial)
    if any(x in ctx_lower for x in ['direct-entry captain', 'direct entry captain', 'dec captain', 'experienced captain', 'type rated']):
        return 'dec_captain'
    
    # DEC - check abbreviations and URL patterns
    if any(x in wide_context for x in ['dec-referral', '/dec', ' dec ']):
        return 'dec_captain'
    
    # DEC captain - high amount heuristic
    if amount >= 90000:  # $90k+ very likely DEC
        if any(x in wide_context for x in ['captain', 'entry captain', 'direct entry', 'experienced']):
            return 'dec_captain'
    
    # Cadet
    if 'cadet' in ctx_lower:
        return 'cadet'
    
    # Retention
    if 'retention' in ctx_lower:
        return 'retention'
    
    # First officer sign-on (explicit FO or lower amounts with new hire)
    if any(x in ctx_lower for x in ['first officer', 'fo ']):
        return 'fo_sign_on'
    
    # New hire with moderate amounts
    if 'new hire' in ctx_lower and amount < 60000:
        return 'fo_sign_on'
    
    return 'unknown'


def extract_amounts_classified(text: str) -> List[Tuple[float, str, str]]:
    """Extract dollar amounts with context and classify."""
    text = text.replace('&nbsp;', ' ').replace('&#8217;', "'").replace('\n', ' ')
    amt_pattern = re.compile(r'\$\s?(\d{1,3}(?:\s?,\s?\d{3})+|\d+(?:\.\d+)?\s?[Kk])', re.IGNORECASE)
    
    results = []
    
    for m in amt_pattern.finditer(text):
        val_str = m.group(1).replace(' ', '').replace(',', '')
        if val_str[-1] in 'kK':
            value = float(val_str[:-1]) * 1000
        else:
            value = float(val_str)
        
        if not (1000 <= value <= 250000):
            continue
        
        # Wider context window
        ctx_start = max(0, m.start() - 100)
        ctx_end = min(len(text), m.end() + 100)
        ctx = text[ctx_start:ctx_end]
        
        has_positive = bool(re.search(r'bonus|retention|incentive|sign|cadet', ctx, re.IGNORECASE))
        has_negative = bool(re.search(
            r'first year(?! bonus)|total compensation|combined|annual salary|per month|\d+.*hour.*guarantee|between',
            ctx,
            re.IGNORECASE
        ))
        
        if has_positive and not has_negative:
            bonus_type = classify_bonus(value, ctx)
            results.append((value, ctx, bonus_type))
    
    return results


async def fetch_playwright(url: str, timeout: int = 60000) -> Tuple[str, int, bytes]:
    """Fetch via Playwright with screenshot (stealth-ish for Akamai sites)."""
    from playwright.async_api import async_playwright
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--disable-blink-features=AutomationControlled'],
        )
        context = await browser.new_context(
            user_agent=(
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
            ),
            viewport={'width': 1366, 'height': 900},
            locale='en-US',
            timezone_id='America/New_York',
        )
        await context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        
        page = await context.new_page()
        # Many recruiting sites never reach networkidle; use domcontentloaded + settle.
        await page.goto(url, wait_until='domcontentloaded', timeout=timeout)
        await page.wait_for_timeout(4000)
        html = await page.content()
        screenshot = await page.screenshot(full_page=True)
        await browser.close()
        
        return html, len(html), screenshot


def is_valid_pilot_recruiting_page(text: str) -> bool:
    """True when page looks like a real pilot recruiting page (not a WAF shell)."""
    lower = text.lower()
    markers = ('pilot', 'first officer', 'captain', 'airline', 'flight')
    return sum(1 for m in markers if m in lower) >= 2


LAST_GOOD_LIVE_PATH = Path(__file__).parent.parent / 'data' / 'snapshots' / 'last_good_live.json'


def load_last_good_live() -> Dict[str, dict]:
    if LAST_GOOD_LIVE_PATH.exists():
        try:
            return json.loads(LAST_GOOD_LIVE_PATH.read_text())
        except Exception:
            return {}
    return {}


def save_last_good_live(carrier_key: str, result: 'LiveExtractionResult') -> None:
    """Persist only successful LIVE fetches (never archive/fallback sources)."""
    if result.confidence in ('failed', 'blocked', 'excluded'):
        return
    if not result.extraction_success:
        return
    if 'web.archive.org' in (result.url or ''):
        return
    store = load_last_good_live()
    store[carrier_key] = result.to_dict()
    LAST_GOOD_LIVE_PATH.parent.mkdir(parents=True, exist_ok=True)
    LAST_GOOD_LIVE_PATH.write_text(json.dumps(store, indent=2))


def apply_last_good_live(carrier_key: str, result: 'LiveExtractionResult') -> None:
    """When blocked, keep last good LIVE fetch fields and date for display."""
    prev = load_last_good_live().get(carrier_key)
    if not prev:
        result.excerpts.append('Last good live fetch: none')
        return
    result.last_good_live = {
        'fetched_at': prev.get('fetched_at'),
        'url': prev.get('url'),
        'fo_sign_on_bonus': prev.get('fo_sign_on_bonus'),
        'cadet_bonus': prev.get('cadet_bonus'),
        'dec_captain_bonus': prev.get('dec_captain_bonus'),
        'pay_rates': prev.get('pay_rates') or {},
        'minimums_text': prev.get('minimums_text') or '',
        'excerpts': prev.get('excerpts') or [],
        'confidence': prev.get('confidence'),
    }
    result.excerpts.append(
        f"Last good live fetch: {prev.get('fetched_at')} ({prev.get('url')})"
    )


def finalize_confidence(result: 'LiveExtractionResult') -> None:
    """Set confidence after extraction. Pay/minimums/none-posted count as success."""
    if result.fetch_blocked:
        result.confidence = 'blocked'
        return
    if result.bonuses:
        result.confidence = 'high' if len(result.bonuses) >= 2 else 'medium'
        result.extraction_success = True
        return
    if result.pay_rates or result.minimums:
        result.confidence = 'medium'
        result.extraction_success = True
        return
    if result.excerpts and any('none posted' in e.lower() for e in result.excerpts):
        result.confidence = 'medium'
        result.extraction_success = True
        return
    if not result.extraction_success:
        result.confidence = 'failed'


async def fetch_and_extract_carrier_v3(carrier_key: str, config: dict, snapshot_dir: Path) -> LiveExtractionResult:
    """Fetch and extract one carrier with rigorous failure detection."""
    carrier_info = config[carrier_key]
    result = LiveExtractionResult(carrier_info['name'], carrier_info['code'])
    urls = [carrier_info['url']] + list(carrier_info.get('fallback_urls', []))
    result.url = urls[0]
    
    # Create carrier snapshot directory
    carrier_snap_dir = snapshot_dir / carrier_key
    carrier_snap_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        html, size, screenshot = '', 0, None
        last_err = None
        for attempt_url in urls:
            result.url = attempt_url
            try:
                if carrier_info.get('fetch_mode') == 'playwright':
                    print(f"  Fetching {carrier_info['name']} via Playwright... ({attempt_url})")
                    html, size, screenshot = await fetch_playwright(attempt_url)
                else:
                    print(f"  Fetching {carrier_info['name']} via HTTP... ({attempt_url})")
                    headers = {
                        'User-Agent': (
                            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                            '(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
                        )
                    }
                    r = requests.get(attempt_url, headers=headers, timeout=30, allow_redirects=True)
                    r.raise_for_status()
                    html, size = r.text, len(r.text)
                    screenshot = None
                # Skip WAF shells and try next URL
                soup_probe = BeautifulSoup(html, 'lxml')
                text_probe = soup_probe.get_text(' ', strip=True)
                if detect_bot_challenge(html, text_probe):
                    last_err = f"Access denied / bot challenge at {attempt_url}"
                    print(f"    BLOCKED at {attempt_url}, trying next URL if any")
                    continue
                break
            except Exception as e:
                last_err = f"{type(e).__name__}: {e}"
                print(f"    URL failed ({attempt_url}): {last_err}")
                continue
        else:
            # Live site blocked (e.g. Akamai on Envoy/PSA). No archive fallback.
            result.fetch_success = False
            result.fetch_blocked = True
            result.failure_reason = last_err or 'All live URLs blocked or failed'
            result.confidence = 'blocked'
            apply_last_good_live(carrier_key, result)
            print(f"    ALERT: FETCH FAILED for {carrier_info['name']}: {result.failure_reason}")
            return result
        
        result.html_size = size
        result.fetch_success = True
        
        # Save HTML snapshot
        html_path = carrier_snap_dir / 'page.html'
        html_path.write_text(html, encoding='utf-8')
        result.html_path = str(html_path)
        
        # Save screenshot if available
        if screenshot:
            screenshot_path = carrier_snap_dir / 'page.png'
            screenshot_path.write_bytes(screenshot)
            result.screenshot_path = str(screenshot_path)
        
        # Respect crawl-delay
        crawl_delay = carrier_info.get('crawl_delay', 0)
        if crawl_delay > 0:
            print(f"    Respecting crawl-delay: {crawl_delay}s")
            time.sleep(crawl_delay)
        
        # Parse
        soup = BeautifulSoup(html, 'lxml')
        text = soup.get_text()
        
        # Detect bot challenge (final page)
        if detect_bot_challenge(html, text):
            result.fetch_blocked = True
            result.failure_reason = "Bot challenge or access denied page detected"
            result.confidence = 'blocked'
            apply_last_good_live(carrier_key, result)
            print(f"    ALERT: FETCH FAILED for {carrier_info['name']}: {result.failure_reason}")
            return result
        
        # Extract bonuses with classification
        amounts = extract_amounts_classified(text)
        if amounts:
            for amt, ctx, initial_type in amounts:
                # Re-classify with full text context
                bonus_type = classify_bonus(amt, ctx, text)
                result.bonuses.append(BonusExtraction(amt, bonus_type, ctx))
                
                # Classify into buckets
                if bonus_type == 'fo_sign_on' and not result.fo_sign_on_bonus:
                    result.fo_sign_on_bonus = amt
                elif bonus_type == 'cadet' and not result.cadet_bonus:
                    result.cadet_bonus = amt
                elif bonus_type == 'dec_captain' and not result.dec_captain_bonus:
                    result.dec_captain_bonus = amt
        
        # Extract minimums
        # Total time
        tt_matches = re.finditer(r'(\d{3,4})\s*(?:hours?|hrs?)\s*(?:total|tt)', text, re.IGNORECASE)
        for match in tt_matches:
            tt = int(match.group(1))
            if 250 <= tt <= 3000:
                result.minimums['total_time'] = tt
                break
        
        # Certificate
        if re.search(r'r-atp|restricted atp', text, re.IGNORECASE):
            result.minimums['certificate'] = 'R-ATP or ATP'
        elif re.search(r'\batp\b', text, re.IGNORECASE):
            result.minimums['certificate'] = 'ATP'
        
        if result.minimums:
            mins_parts = []
            if 'total_time' in result.minimums:
                mins_parts.append(f"{result.minimums['total_time']} TT")
            if 'certificate' in result.minimums:
                mins_parts.append(result.minimums['certificate'])
            result.minimums_text = ', '.join(mins_parts)
        
        # Pay rates (broader patterns: /hr, per hour, hourly)
        pay_pattern = re.compile(
            r'\$(\d+(?:\.\d{1,2})?)\s*(?:/\s*(?:hr|hour)|per\s*hour|hourly)',
            re.IGNORECASE,
        )
        for match in pay_pattern.finditer(text):
            rate = float(match.group(1))
            if 50 <= rate <= 300:
                context = text[max(0, match.start() - 50):match.end() + 30].lower()
                if 'first officer' in context or re.search(r'\bfo\b', context):
                    result.pay_rates['first_officer'] = rate
                elif 'captain' in context:
                    result.pay_rates['captain'] = rate
        
        # Endeavor (and similar): valid recruiting page with no posted bonus/pay
        if (
            not result.bonuses
            and not result.pay_rates
            and is_valid_pilot_recruiting_page(text)
            and carrier_info.get('allow_none_posted', False)
        ):
            result.excerpts.append('Sign-on bonus: none posted on recruiting page')
        
        # Build excerpts
        if result.fo_sign_on_bonus:
            result.excerpts.append(f"FO Sign-on: ${result.fo_sign_on_bonus:,.0f}")
        if result.cadet_bonus:
            result.excerpts.append(f"Cadet: ${result.cadet_bonus:,.0f}")
        if result.dec_captain_bonus:
            result.excerpts.append(f"DEC Captain: ${result.dec_captain_bonus:,.0f}")
        if result.minimums_text:
            result.excerpts.append(f"Minimums: {result.minimums_text}")
        if result.pay_rates:
            result.excerpts.append(f"Pay: {result.pay_rates}")
        
        finalize_confidence(result)
        
        # Determine overall success
        if not result.extraction_success:
            result.failure_reason = f"No extractable data found in {size} byte page"
            result.confidence = 'failed'
            apply_last_good_live(carrier_key, result)
            print(f"    ALERT: FETCH FAILED for {carrier_info['name']}: {result.failure_reason}")
        else:
            save_last_good_live(carrier_key, result)
            print(f"    OK Extracted: {len(result.excerpts)} items, confidence: {result.confidence}")
        
    except Exception as e:
        result.fetch_success = False
        result.fetch_error = f"{type(e).__name__}: {str(e)}"
        result.failure_reason = result.fetch_error
        result.confidence = 'failed'
        apply_last_good_live(carrier_key, result)
        print(f"    ALERT: FETCH FAILED for {carrier_info['name']}: {result.fetch_error}")
    
    return result


async def fetch_all_carriers_v3() -> Dict[str, LiveExtractionResult]:
    """Fetch all carriers with rigorous extraction (Pass 4: 10 carriers)."""
    config = {
        # Original 6 carriers
        'endeavor': {
            'name': 'Endeavor Air',
            'code': '9E',
            # Compensation HTML is on blocked S3; landing page is valid but posts no dollar amounts.
            'url': 'https://www.endeavorair.com/pilots',
            'fallback_urls': [
                'https://www.endeavorair.com/content/endeavor-air/en_us/careers/pilots.html',
            ],
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'allow_none_posted': True,
            'notes': 'Compensation page 403 on S3; landing page used with none-posted allowed'
        },
        'envoy': {
            'name': 'Envoy Air',
            'code': 'MQ',
            # Primary site is Akamai-protected from many cloud IPs.
            'url': 'https://www.envoyair.com/careers/pilots/',
            'fallback_urls': [
                'https://www.envoyair.com/pilots',
                'https://www.envoyair.com/careers/',
            ],
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'Akamai WAF often blocks live fetch; mark blocked, keep last good LIVE only'
        },
        'piedmont': {
            'name': 'Piedmont Airlines',
            'code': 'PT',
            'url': 'https://piedmont-airlines.com/pilots/',
            'fetch_mode': 'http',
            'crawl_delay': 10,
            'notes': 'Static HTML, robots.txt Crawl-delay: 10'
        },
        'mesa': {
            'name': 'Mesa Airlines',
            'code': 'YV',
            'url': 'https://www.mesa-air.com/home-1',
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'Squarespace site, client-rendered'
        },
        'psa': {
            'name': 'PSA Airlines',
            'code': 'OH',
            'url': 'https://psaairlines.com/first-officers/',
            'fallback_urls': [
                'https://www.psaairlines.com/first-officers/',
                'https://psaairlines.com/pilots/',
                'https://psaairlines.com/careers/',
            ],
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'Akamai WAF often blocks live fetch; mark blocked, keep last good LIVE only'
        },
        'republic': {
            'name': 'Republic Airways',
            'code': 'YX',
            'url': 'https://careers.rjet.com/airline-careers/pilot/',
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'Next.js careers site; pay rates count as extraction success'
        },
        # Pass 4: Added carriers
        'air_wisconsin': {
            'name': 'Air Wisconsin',
            'code': 'ZW',
            'url': 'https://www.airwis.com/pilots',
            'fetch_mode': 'http',
            'crawl_delay': 0,
            'notes': 'No robots.txt, accessible via HTTP'
        },
        'gojet': {
            'name': 'GoJet Airlines',
            'code': 'G7',
            'url': 'https://www.gojetairlines.com/pilot',
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'WordPress site, robots.txt allows crawl'
        },
        'commutair': {
            'name': 'CommutAir',
            'code': 'C5',
            'url': 'https://www.commutair.com/careers',
            'fetch_mode': 'playwright',
            'crawl_delay': 0,
            'notes': 'Careers parent page'
        },
        'skywest': {
            'name': 'SkyWest Airlines',
            'code': 'OO',
            'url': 'https://www.skywest.com/skywest-airline-jobs/pilot-jobs/',
            'fetch_mode': 'excluded',
            'crawl_delay': 0,
            'notes': 'Terms of use bar automated access and data compilation'
        }
    }
    
    # Create snapshot directory
    snapshot_dir = Path(__file__).parent.parent / 'data' / 'snapshots' / f'regionals_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Fetching live regional recruiting pages (v3 rigorous extraction)...")
    print(f"Snapshots: {snapshot_dir}")
    
    results = {}
    
    for carrier_key in config.keys():
        # Skip excluded carriers
        if config[carrier_key].get('fetch_mode') == 'excluded':
            result = LiveExtractionResult(config[carrier_key]['name'], config[carrier_key]['code'])
            result.url = config[carrier_key]['url']
            result.fetch_success = False
            result.failure_reason = config[carrier_key].get('notes', 'Excluded: Terms bar automated access')
            result.confidence = 'excluded'
            results[carrier_key] = result
            print(f"  SKIP {config[carrier_key]['name']} - EXCLUDED: {result.failure_reason}")
            continue
        
        result = await fetch_and_extract_carrier_v3(carrier_key, config, snapshot_dir)
        results[carrier_key] = result
        
        # Small delay between carriers
        await asyncio.sleep(2)
    
    return results, snapshot_dir


def emit_loud_alerts(results: Dict[str, LiveExtractionResult]) -> int:
    """Loud alert whenever a tracked carrier fetch/extraction fails. SkyWest excluded is OK."""
    failed = []
    for key, result in results.items():
        if result.confidence == 'excluded':
            continue
        if result.confidence in ('failed', 'blocked') or not result.extraction_success:
            failed.append(result)
    if not failed:
        print("\nALERT CHECK: all tracked carriers fetched successfully")
        return 0
    print("\n" + "!" * 80)
    print(f"ALERT: {len(failed)} CARRIER FETCH FAILURE(S)")
    print("!" * 80)
    for result in failed:
        print(f"  ALERT: {result.carrier} ({result.code}) confidence={result.confidence}")
        print(f"         reason: {result.failure_reason}")
        print(f"         url: {result.url}")
    print("!" * 80)
    return len(failed)


def save_live_results_v3(results: Dict[str, LiveExtractionResult], snapshot_dir: Path):
    """Save v3 results with detailed status."""
    data = {
        'generated_at': datetime.now().isoformat(),
        'snapshot_dir': str(snapshot_dir),
        'carriers': {k: v.to_dict() for k, v in results.items()}
    }
    
    output_path = snapshot_dir / 'extraction_results.json'
    output_path.write_text(json.dumps(data, indent=2))
    
    # Also write a stable path used by the site/pipeline
    stable = Path(__file__).parent.parent / 'data' / 'snapshots' / 'live_regionals_latest.json'
    stable.write_text(json.dumps(data, indent=2))
    
    print(f"\nSaved to {output_path}")
    print(f"Stable copy: {stable}")
    return output_path


if __name__ == '__main__':
    results, snapshot_dir = asyncio.run(fetch_all_carriers_v3())
    
    print("\n" + "=" * 80)
    print("EXTRACTION SUMMARY (v3 Rigorous)")
    print("=" * 80)
    
    success_count = sum(1 for r in results.values() if r.extraction_success)
    blocked_count = sum(1 for r in results.values() if r.fetch_blocked)
    
    print(f"Fetched: {len([r for r in results.values() if r.fetch_success])}/{len(results)}")
    print(f"Extracted: {success_count}/{len(results)}")
    print(f"Blocked: {blocked_count}/{len(results)}")
    
    for key, result in results.items():
        if result.extraction_success:
            status = "OK"
        elif result.confidence == 'excluded':
            status = "SKIP"
        elif result.fetch_blocked:
            status = "BLOCKED"
        else:
            status = "FAIL"
        
        print(f"\n{status} {result.carrier} ({result.code}) - {result.confidence.upper()}")
        if result.extraction_success:
            if result.fo_sign_on_bonus:
                print(f"  FO Sign-on: ${result.fo_sign_on_bonus:,.0f}")
            if result.cadet_bonus:
                print(f"  Cadet: ${result.cadet_bonus:,.0f}")
            if result.dec_captain_bonus:
                print(f"  DEC Captain: ${result.dec_captain_bonus:,.0f}")
            if result.minimums_text:
                print(f"  Minimums: {result.minimums_text}")
            if result.pay_rates:
                print(f"  Pay: {result.pay_rates}")
            for ex in result.excerpts:
                if 'none posted' in ex.lower():
                    print(f"  {ex}")
        else:
            print(f"  Failure: {result.failure_reason}")
        
        print(f"  HTML: {result.html_path}")
        if result.screenshot_path:
            print(f"  Screenshot: {result.screenshot_path}")
    
    save_live_results_v3(results, snapshot_dir)
    n_alerts = emit_loud_alerts(results)
    raise SystemExit(1 if n_alerts else 0)
