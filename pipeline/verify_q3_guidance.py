"""
Verify Q3 2026 earnings guidance from actual filings.
Fetches EX-99.1 exhibits (earnings releases) from Q3 earnings 8-Ks.
"""
import requests
import json
import time
import re
from bs4 import BeautifulSoup

USER_AGENT = 'V1Report derek.farmer@logifi.io'
RATE_LIMIT = 0.11

def fetch_filing_documents(cik, accession):
    """Fetch filing index to find exhibits."""
    headers = {'User-Agent': USER_AGENT}
    accession_no_dash = accession.replace('-', '')
    
    # Get filing index
    index_url = f'https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=8-K&dateb=&owner=exclude&count=1&search_text='
    
    # Build direct URLs to documents
    base_url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dash}/'
    
    documents_to_try = []
    
    # Try EX-99.1 (earnings release) - various naming patterns
    for pattern in ['ex99-1.htm', 'ex991.htm', 'ex99_1.htm', 'dex991.htm', 'd991.htm']:
        documents_to_try.append(('EX-99.1', base_url + pattern))
    
    # Try primary document
    # Will be provided by caller
    
    return documents_to_try

def fetch_document(url):
    """Fetch document with rate limiting."""
    headers = {'User-Agent': USER_AGENT}
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            return resp.text
    except Exception as e:
        print(f"    Error fetching {url}: {e}")
    
    return None

def search_capacity_guidance(html_text, carrier_name):
    """Search for capacity/hiring guidance in HTML document."""
    if not html_text:
        return []
    
    # Parse HTML
    soup = BeautifulSoup(html_text, 'html.parser')
    text = soup.get_text()
    
    # Split into sentences
    sentences = re.split(r'[.!?]+\\n', text)
    
    matches = []
    
    for sent in sentences:
        sent_clean = ' '.join(sent.strip().split())
        if len(sent_clean) < 50 or len(sent_clean) > 500:
            continue
        
        sent_lower = sent_clean.lower()
        
        # Filter junk
        if any(x in sent_lower for x in ['onclick', 'javascript', '</', 'style=', 'function(', 'var ']):
            continue
        
        # Pilot hiring (forward-looking)
        if 'pilot' in sent_lower:
            if any(kw in sent_lower for kw in ['hire', 'hiring', 'recruit']):
                if any(fwd in sent_lower for fwd in ['expect', 'plan', 'will', '2026', '2027', 'fourth quarter', 'full year']):
                    matches.append(('Pilot Hiring', sent_clean))
                    continue
        
        # Capacity guidance with percentages
        if 'capacity' in sent_lower:
            if '%' in sent_clean or 'percent' in sent_lower:
                if any(fwd in sent_lower for fwd in ['expect', 'plan', 'forecast', 'guidance', 'outlook', 'fourth quarter', 'full year', '2026', '2027']):
                    # Must mention growth/increase/decrease
                    if any(kw in sent_lower for kw in ['up', 'down', 'increase', 'decrease', 'growth', 'decline']):
                        matches.append(('Capacity Guidance', sent_clean))
                        continue
        
        # ASM growth
        if 'asm' in sent_lower or 'available seat mile' in sent_lower:
            if '%' in sent_clean or 'percent' in sent_lower:
                if any(fwd in sent_lower for fwd in ['expect', 'forecast', 'guidance', 'outlook', 'fourth quarter', 'full year', '2026', '2027']):
                    matches.append(('ASM/Capacity Guidance', sent_clean))
                    continue
    
    return matches[:5]

def verify_q3_guidance():
    """Verify guidance from Q3 earnings 8-Ks."""
    print("Q3 2026 EARNINGS GUIDANCE VERIFICATION")
    print("="*80)
    
    # Load Q3 earnings filings
    with open('/tmp/q3_earnings_filings.json') as f:
        filings = json.load(f)
    
    verified_guidance = []
    health_alerts = []
    
    for filing in filings:
        print(f"\\n{filing['name']} ({filing['ticker']}):")
        print(f"  8-K filed {filing['filing_date']}")
        
        # Try EX-99.1 exhibits first
        base_url = f"https://www.sec.gov/Archives/edgar/data/{filing['cik']}/{filing['accession'].replace('-', '')}/"
        
        found_doc = False
        
        # Try EX-99.1 patterns
        for pattern in ['ex99-1.htm', 'ex991.htm', 'ex99_1.htm', 'dex991.htm']:
            url = base_url + pattern
            content = fetch_document(url)
            
            if content:
                print(f"  ✓ Found EX-99.1: {pattern}")
                matches = search_capacity_guidance(content, filing['name'])
                
                if matches:
                    print(f"    Found {len(matches)} guidance statement(s):")
                    for category, quote in matches:
                        display = quote if len(quote) < 150 else quote[:147] + "..."
                        print(f"      [{category}] {display}")
                        
                        verified_guidance.append({
                            'airline': filing['name'],
                            'ticker': filing['ticker'],
                            'category': category,
                            'quote': quote,
                            'source_url': url,
                            'filing_date': filing['filing_date'],
                            'document': 'EX-99.1 (Earnings Release)'
                        })
                    
                    found_doc = True
                    break
                else:
                    print(f"    No forward guidance found in EX-99.1")
                    found_doc = True
                    break
        
        # Fallback to primary document
        if not found_doc and filing.get('primary_document'):
            url = base_url + filing['primary_document']
            content = fetch_document(url)
            
            if content:
                print(f"  ✓ Found primary doc: {filing['primary_document']}")
                matches = search_capacity_guidance(content, filing['name'])
                
                if matches:
                    for category, quote in matches:
                        verified_guidance.append({
                            'airline': filing['name'],
                            'ticker': filing['ticker'],
                            'category': category,
                            'quote': quote,
                            'source_url': url,
                            'filing_date': filing['filing_date'],
                            'document': 'Primary Document'
                        })
                found_doc = True
            else:
                health_alerts.append(f"❌ HEALTH ALERT: {filing['name']} - Could not retrieve filing documents")
                print(f"  ❌ HEALTH ALERT: Could not retrieve filing documents")
        
        if not found_doc:
            health_alerts.append(f"❌ HEALTH ALERT: {filing['name']} - Could not retrieve any documents")
            print(f"  ❌ HEALTH ALERT: Could not retrieve any documents")
    
    print("\\n" + "="*80)
    print("VERIFIED GUIDANCE")
    print("="*80)
    
    if health_alerts:
        print("\\n⚠️ HEALTH ALERTS:")
        for alert in health_alerts:
            print(alert)
    
    if not verified_guidance:
        print("\\n❌ No forward-looking pilot hiring or capacity guidance found.")
    else:
        print(f"\\n✓ Found {len(verified_guidance)} verified guidance item(s):\\n")
        for item in verified_guidance:
            print(f"• {item['airline']} ({item['ticker']}) - {item['category']}")
            print(f"  \\\"{item['quote']}\\\"")
            print(f"  Source: {item['source_url']}")
            print(f"  Filed: {item['filing_date']} ({item['document']})")
            print()
    
    return verified_guidance, health_alerts

if __name__ == '__main__':
    verify_q3_guidance()
