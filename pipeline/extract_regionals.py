"""
Regional airline recruiting page extraction.
Per-carrier parsers for bonuses and minimums, with regex fallback.
"""
import re
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from bs4 import BeautifulSoup


class ExtractionResult:
    """Result of extracting data from a recruiting page."""
    
    def __init__(self, carrier: str, url_key: str):
        self.carrier = carrier
        self.url_key = url_key
        self.bonus: Optional[float] = None
        self.bonus_type: Optional[str] = None
        self.bonus_context: str = ''
        self.dec_captain_bonus: Optional[float] = None
        self.minimums: Dict[str, any] = {}
        self.minimums_text: str = ''
        self.pay_rates: Dict[str, float] = {}
        self.errors: List[str] = []
        self.excerpts: List[str] = []  # For approval email
        self.confidence: str = 'low'  # low, medium, high, blocked
    
    def to_dict(self) -> dict:
        return {
            'carrier': self.carrier,
            'url_key': self.url_key,
            'bonus': self.bonus,
            'bonus_type': self.bonus_type,
            'bonus_context': self.bonus_context,
            'dec_captain_bonus': self.dec_captain_bonus,
            'minimums': self.minimums,
            'minimums_text': self.minimums_text,
            'pay_rates': self.pay_rates,
            'errors': self.errors,
            'excerpts': self.excerpts,
            'confidence': self.confidence
        }


def extract_amounts_regex(text: str) -> List[Tuple[float, str]]:
    """
    Extract dollar amounts and their context from text.
    Ported from backtest bonus.py with improved filtering.
    
    Returns:
        List of (amount, context_window) tuples
    """
    # Clean text
    text = text.replace('&nbsp;', ' ').replace('&#8217;', "'")
    
    # Pattern for dollar amounts: $10,000 or $10k
    amt_pattern = re.compile(r'\$\s?(\d{1,3}(?:\s?,\s?\d{3})+|\d+(?:\.\d+)?\s?[Kk])', re.IGNORECASE)
    
    results = []
    
    for m in amt_pattern.finditer(text):
        # Parse amount
        val_str = m.group(1).replace(' ', '').replace(',', '')
        if val_str[-1] in 'kK':
            value = float(val_str[:-1]) * 1000
        else:
            value = float(val_str)
        
        # Only consider reasonable bonus amounts
        if not (10000 <= value <= 250000):
            continue
        
        # Extract context window (45 chars before and after)
        ctx = text[max(0, m.start() - 45):m.end() + 45].lower()
        
        # Must have positive indicators
        has_positive = bool(re.search(r'bonus|retention|incentive|sign', ctx))
        
        # Must NOT have negative indicators
        has_negative = bool(re.search(
            r'first year|total compensation|combined|annual salary|captain pay|between|up to|per month',
            ctx
        ))
        
        if has_positive and not has_negative:
            results.append((value, text[max(0, m.start() - 45):m.end() + 45]))
    
    return results


def extract_endeavor(html: str, url_key: str) -> ExtractionResult:
    """Extract Endeavor Air data."""
    result = ExtractionResult('Endeavor Air', url_key)
    
    soup = BeautifulSoup(html, 'lxml')
    text = soup.get_text()
    
    if url_key == 'compensation':
        # Extract pay rates
        # Look for patterns like "$106.66/hr" or "$106.66 per hour"
        pay_pattern = re.compile(r'\$(\d+\.?\d*)\s*(?:/hr|per hour)', re.IGNORECASE)
        for match in pay_pattern.finditer(text):
            rate = float(match.group(1))
            context = text[max(0, match.start() - 30):match.end() + 30]
            if 'first' in context.lower() or 'year 1' in context.lower():
                result.pay_rates['first_officer_first_year'] = rate
            elif 'captain' in context.lower():
                result.pay_rates['captain'] = rate
        
        # Endeavor: no sign-on bonus typically seen
        result.excerpts.append(f"Pay rates found: {result.pay_rates}")
        result.confidence = 'medium'
    
    elif url_key == 'qualifications':
        # Minimums may be in an image - note this
        if 'minimum' in text.lower():
            result.minimums_text = "Minimum qualifications present (may be in image)"
            result.excerpts.append("Qualifications page requires image OCR for minimums")
            result.confidence = 'low'
    
    # Try regex fallback for bonuses
    amounts = extract_amounts_regex(text)
    if amounts:
        result.bonus = max(a[0] for a in amounts)
        result.bonus_context = amounts[0][1]
        result.excerpts.append(f"Potential bonus: ${result.bonus:,.0f} in context: ...{result.bonus_context}...")
    
    return result


def extract_envoy(html: str, url_key: str) -> ExtractionResult:
    """Extract Envoy Air data. ToS-restricted: SHORT FACTS only."""
    result = ExtractionResult('Envoy Air', url_key)
    
    text = BeautifulSoup(html, 'lxml').get_text()
    
    # Look for pilot supply premium
    if '50%' in text and 'pilot supply' in text.lower():
        result.bonus_context = "50% Pilot Supply premium mentioned"
        result.excerpts.append("50% Pilot Supply premium mentioned")
    
    # Pay rates
    pay_pattern = re.compile(r'\$(\d+)\s*(?:per hour|/hr)', re.IGNORECASE)
    for match in pay_pattern.finditer(text):
        rate = float(match.group(1))
        context = text[max(0, match.start() - 40):match.end() + 20].lower()
        if 'starting' in context or 'first' in context:
            result.pay_rates['starting'] = rate
            result.excerpts.append(f"Starting pay: ${rate}/hr")
    
    # Minimums
    if 'minimum qualification' in text.lower():
        result.minimums_text = "Minimum qualifications section present"
    
    # Try regex for bonuses
    amounts = extract_amounts_regex(text)
    if amounts:
        result.bonus = max(a[0] for a in amounts)
        result.bonus_context = amounts[0][1]
        result.excerpts.append(f"Potential bonus: ${result.bonus:,.0f}")
    
    result.confidence = 'medium' if result.excerpts else 'low'
    return result


def extract_piedmont(html: str, url_key: str) -> ExtractionResult:
    """Extract Piedmont Airlines data."""
    result = ExtractionResult('Piedmont Airlines', url_key)
    
    text = BeautifulSoup(html, 'lxml').get_text()
    
    # Pay rates
    pay_pattern = re.compile(r'\$(\d+(?:\.\d{2})?)\s*/\s*hr', re.IGNORECASE)
    for match in pay_pattern.finditer(text):
        rate = float(match.group(1))
        context = text[max(0, match.start() - 30):match.end() + 30].lower()
        if 'fo' in context or 'first officer' in context:
            result.pay_rates['first_officer'] = rate
        elif 'captain' in context:
            result.pay_rates['captain'] = rate
    
    # Cadet program bonus
    if 'cadet' in text.lower():
        cadet_match = re.search(r'\$\s?(\d{1,3},?\d{3})\s*bonus', text, re.IGNORECASE)
        if cadet_match:
            result.bonus = float(cadet_match.group(1).replace(',', ''))
            result.bonus_context = "Cadet program bonus (not FO sign-on)"
            result.excerpts.append(f"Cadet program: ${result.bonus:,.0f} bonus")
    
    # Try regex for other bonuses
    amounts = extract_amounts_regex(text)
    if amounts and not result.bonus:
        result.bonus = max(a[0] for a in amounts)
        result.bonus_context = amounts[0][1]
    
    # Minimums
    if '500' in text and 'total time' in text.lower():
        result.minimums['total_time'] = 500
        result.minimums_text = "500 TT for cadet program"
    
    result.confidence = 'high' if result.pay_rates or result.bonus else 'medium'
    result.excerpts.append(f"Pay: {result.pay_rates}")
    
    return result


def extract_mesa(html: str, url_key: str) -> ExtractionResult:
    """Extract Mesa Airlines data from Mesa's own page only.

    Ignore third-party ad blocks (e.g. Bridge Air wet-rate copy). Label DEC vs FO
    bonuses from nearby context; do not invent ATP / FO pay from ads.
    """
    result = ExtractionResult('Mesa Airlines', url_key)

    soup = BeautifulSoup(html, 'lxml')
    # Drop common ad / iframe / partner blocks before text extraction
    for tag in soup.find_all(['script', 'style', 'iframe', 'ins', 'aside']):
        tag.decompose()
    for tag in soup.find_all(True, class_=re.compile(r'ad[-_]?|sponsor|partner|bridge', re.I)):
        tag.decompose()
    for tag in soup.find_all(string=re.compile(r'Bridge Air|wet rate|wet-lease', re.I)):
        parent = getattr(tag, 'parent', None)
        if parent is not None and parent.name:
            parent.decompose()

    text = soup.get_text(' ', strip=True)
    lower = text.lower()

    amounts = extract_amounts_regex(text)
    if amounts:
        amounts_sorted = sorted(amounts, key=lambda x: x[0], reverse=True)
        fo_amt = None
        dec_amt = None
        for amt, ctx in amounts_sorted:
            ctx_l = ctx.lower()
            if 'dec' in ctx_l or 'direct entry' in ctx_l:
                if dec_amt is None:
                    dec_amt = amt
                    result.excerpts.append(f"DEC Captain: ${amt:,.0f}")
            elif any(k in ctx_l for k in ('fo', 'first officer', 'sign-on', 'sign on', 'new hire')):
                if fo_amt is None and amt < 80000:
                    fo_amt = amt
                    result.excerpts.append(f"FO Sign-on: ${amt:,.0f}")
        # Prefer explicit FO + DEC split; fall back carefully
        if fo_amt is not None:
            result.bonus = fo_amt
            result.bonus_type = 'FO Sign-on'
            result.bonus_context = f"FO Sign-on: ${fo_amt:,.0f}"
        if dec_amt is not None:
            result.dec_captain_bonus = dec_amt
        if result.bonus is None and amounts_sorted:
            # Only take largest if clearly Mesa career context and not wet-rate language
            top_amt, top_ctx = amounts_sorted[0]
            if 'wet' not in top_ctx.lower() and 'bridge' not in top_ctx.lower():
                if 'dec' in top_ctx.lower() or 'direct entry' in top_ctx.lower():
                    result.dec_captain_bonus = top_amt
                    result.excerpts.append(f"DEC Captain: ${top_amt:,.0f}")
                else:
                    result.bonus = top_amt
                    result.bonus_type = 'FO Sign-on'
                    result.bonus_context = top_ctx
                    result.excerpts.append(f"FO Sign-on: ${top_amt:,.0f}")

    # Pay rates — only accept FO >= $100 (Mesa FO floor); ignore Bridge Air-style $75 wet rates
    pay_pattern = re.compile(r'\$(\d+(?:\.\d{1,2})?)\s*/\s*hr', re.IGNORECASE)
    for match in pay_pattern.finditer(text):
        rate = float(match.group(1))
        context = text[max(0, match.start() - 40):match.end() + 40].lower()
        if 'wet' in context or 'bridge' in context:
            continue
        if ('fo' in context or 'first officer' in context) and rate >= 100:
            result.pay_rates['first_officer'] = rate
        elif 'captain' in context and 'dec' not in context:
            result.pay_rates['captain'] = rate

    # Do not set ATP from page unless Mesa career copy is unambiguous and not an ad
    if re.search(r'\batp\b', lower) and 'bridge' not in lower and 'wet' not in lower:
        # Still skip — prior false positive came from partner ads; leave blank unless dedicated mins block
        pass

    result.confidence = 'high' if (result.bonus or result.dec_captain_bonus) else 'low'
    return result


def extract_psa(html: str, url_key: str) -> ExtractionResult:
    """Extract PSA Airlines data. ToS-restricted: SHORT FACTS only."""
    result = ExtractionResult('PSA Airlines', url_key)
    
    text = BeautifulSoup(html, 'lxml').get_text()
    
    # Look for large bonus amounts
    amounts = extract_amounts_regex(text)
    if amounts:
        result.bonus = max(a[0] for a in amounts)
        
        # Check for experienced captain qualifier
        context = text.lower()
        if 'experienced' in context and 'captain' in context:
            result.bonus_context = f"${result.bonus:,.0f} for experienced captains"
        else:
            result.bonus_context = f"${result.bonus:,.0f} bonus"
        
        result.excerpts.append(result.bonus_context)
    
    # Pay rates
    pay_pattern = re.compile(r'\$(\d+(?:\.\d{2})?)\s*/\s*hr', re.IGNORECASE)
    for match in pay_pattern.finditer(text):
        rate = float(match.group(1))
        context = text[max(0, match.start() - 30):match.end() + 30].lower()
        if 'fo' in context or 'first officer' in context:
            result.pay_rates['first_officer'] = rate
        elif 'captain' in context:
            result.pay_rates['captain'] = rate
    
    # Minimums
    if 'atp' in text.lower() or 'r-atp' in text.lower():
        result.minimums_text = "ATP or R-ATP required"
    
    result.confidence = 'medium' if result.bonus or result.pay_rates else 'low'
    return result


def extract_republic(html: str, url_key: str) -> ExtractionResult:
    """Extract Republic Airways data."""
    result = ExtractionResult('Republic Airways', url_key)
    
    text = BeautifulSoup(html, 'lxml').get_text()
    
    # Republic: look for minimums in job posting
    if 'atp' in text.lower():
        result.minimums_text = "ATP/R-ATP requirements listed"
    
    # Total time requirements
    tt_match = re.search(r'(\d{3,4})\s*(?:hours?|hrs?)\s*total', text, re.IGNORECASE)
    if tt_match:
        result.minimums['total_time'] = int(tt_match.group(1))
    
    # Try regex for bonuses (but typically not posted)
    amounts = extract_amounts_regex(text)
    # Filter out webpack false positives like "$20"
    amounts = [(a, ctx) for a, ctx in amounts if a >= 1000]
    
    if amounts:
        result.bonus = max(a[0] for a in amounts)
        result.bonus_context = amounts[0][1]
        result.excerpts.append(f"Potential bonus: ${result.bonus:,.0f} (verify - may be false positive)")
    else:
        result.excerpts.append("No sign-on bonus posted")
    
    result.confidence = 'medium'
    return result


EXTRACTORS = {
    'endeavor': extract_endeavor,
    'envoy': extract_envoy,
    'piedmont': extract_piedmont,
    'mesa': extract_mesa,
    'psa': extract_psa,
    'republic': extract_republic
}


def extract_carrier(carrier_key: str, html_paths: Dict[str, Path]) -> Dict[str, ExtractionResult]:
    """
    Extract data from all HTML snapshots for a carrier.
    
    Args:
        carrier_key: Carrier key (e.g. 'endeavor')
        html_paths: Dict mapping url_key to Path of HTML snapshot
    
    Returns:
        Dict mapping url_key to ExtractionResult
    """
    extractor = EXTRACTORS.get(carrier_key)
    if not extractor:
        raise ValueError(f"No extractor for carrier: {carrier_key}")
    
    results = {}
    
    for url_key, html_path in html_paths.items():
        html = html_path.read_text(encoding='utf-8')
        result = extractor(html, url_key)
        results[url_key] = result
    
    return results


def consolidate_carrier_results(results: Dict[str, ExtractionResult]) -> ExtractionResult:
    """
    Consolidate multiple URL results into a single carrier result.
    Takes the highest confidence data from each URL.
    """
    if not results:
        raise ValueError("No results to consolidate")
    
    # Use first result as base
    consolidated = list(results.values())[0]
    
    # Merge data from other URLs
    for result in list(results.values())[1:]:
        if result.bonus and (not consolidated.bonus or result.bonus > consolidated.bonus):
            consolidated.bonus = result.bonus
            consolidated.bonus_context = result.bonus_context
        
        consolidated.pay_rates.update(result.pay_rates)
        consolidated.minimums.update(result.minimums)
        
        if result.minimums_text and not consolidated.minimums_text:
            consolidated.minimums_text = result.minimums_text
        
        consolidated.excerpts.extend(result.excerpts)
        consolidated.errors.extend(result.errors)
        
        # Take highest confidence
        conf_order = {'low': 0, 'medium': 1, 'high': 2}
        if conf_order.get(result.confidence, 0) > conf_order.get(consolidated.confidence, 0):
            consolidated.confidence = result.confidence
    
    return consolidated


if __name__ == '__main__':
    import sys
    from pathlib import Path
    
    if len(sys.argv) < 3:
        print("Usage: python extract_regionals.py <carrier_key> <html_path> [html_path...]")
        sys.exit(1)
    
    carrier_key = sys.argv[1]
    html_paths = {f'url{i}': Path(p) for i, p in enumerate(sys.argv[2:], 1)}
    
    results = extract_carrier(carrier_key, html_paths)
    
    for url_key, result in results.items():
        print(f"\n{url_key}:")
        print(f"  Bonus: ${result.bonus:,.0f}" if result.bonus else "  Bonus: None")
        print(f"  Context: {result.bonus_context}")
        print(f"  Pay rates: {result.pay_rates}")
        print(f"  Minimums: {result.minimums_text}")
        print(f"  Confidence: {result.confidence}")
        print(f"  Excerpts:")
        for exc in result.excerpts:
            print(f"    - {exc}")
