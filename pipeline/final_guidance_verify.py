"""
FINAL guidance verification with correct URLs and EX-99.x parsing.
"""
import requests
import json
import time
import re
from bs4 import BeautifulSoup

USER_AGENT = 'V1Report derek.farmer@logifi.io'
RATE_LIMIT = 0.11

def get_filing_index(cik, accession):
    """Get filing index.json to find all documents."""
    headers = {'User-Agent': USER_AGENT}
    
    # Accession as 18-digit no-dash folder name
    accession_folder = accession.replace('-', '')
    
    # Build index URL
    index_url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_folder}/index.json'
    
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(index_url, headers=headers, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"    ERROR fetching index: {e}")
        return None

def fetch_exhibit_document(cik, accession, filename):
    """Fetch exhibit document and verify 200 status."""
    headers = {'User-Agent': USER_AGENT}
    accession_folder = accession.replace('-', '')
    
    url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_folder}/{filename}'
    
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            return url, resp.text
        else:
            print(f"    HTTP {resp.status_code} for {filename}")
            return url, None
    except Exception as e:
        print(f"    ERROR fetching {filename}: {e}")
        return url, None

def search_forward_guidance(html_text):
    """Extract forward-looking capacity/hiring/fleet guidance sentences."""
    if not html_text:
        return []
    
    # Parse HTML
    soup = BeautifulSoup(html_text, 'html.parser')
    
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.decompose()
    
    text = soup.get_text()
    
    # Split into sentences
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    matches = []
    
    for sent in sentences:
        sent_clean = ' '.join(sent.strip().split())
        
        if len(sent_clean) < 60 or len(sent_clean) > 600:
            continue
        
        sent_lower = sent_clean.lower()
        
        # Filter obvious junk
        if any(x in sent_lower for x in ['<', '>', '{', '}', 'function(', 'var ', '==', 'onclick']):
            continue
        
        # Must be mostly readable
        if sum(1 for c in sent_clean if not c.isprintable()) > len(sent_clean) * 0.05:
            continue
        
        # Pilot hiring (forward-looking)
        if 'pilot' in sent_lower:
            if any(kw in sent_lower for kw in ['hire', 'hiring', 'recruit', 'staffing']):
                if any(fwd in sent_lower for kw in ['expect', 'plan', 'will', 'forecast', 'anticipate', 'outlook']):
                    matches.append(('Pilot Hiring', sent_clean))
                    continue
        
        # Capacity guidance (forward-looking with numbers/direction)
        # Match: capacity/seats + growth/direction, OR future quarter mentions with capacity metrics
        if 'capacity' in sent_lower or 'seats' in sent_lower or 'asm' in sent_lower:
            # Forward-looking OR future quarter mention
            has_forward = any(fwd in sent_lower for fwd in ['expect', 'forecast', 'outlook', 'plan', 'anticipate', 'fourth quarter', 'december quarter', 'full year', 'next year', '2027', 'sequential'])
            
            # Has direction/growth indicator
            has_direction = any(dir in sent_lower for dir in ['%', 'percent', 'grow', 'growing', 'growth', 'increase', 'decrease', 'up', 'down', 'improve', 'reduction'])
            
            if has_forward and has_direction:
                matches.append(('Capacity Guidance', sent_clean))
                continue
        
        # ASM/unit metrics guidance
        if any(metric in sent_lower for metric in ['asm', 'available seat mile', 'unit revenue', 'unit cost']):
            if any(fwd in sent_lower for fwd in ['expect', 'forecast', 'outlook', 'anticipate', 'fourth quarter', 'december quarter']):
                if '%' in sent_clean or 'percent' in sent_lower or 'grow' in sent_lower:
                    matches.append(('Capacity Guidance', sent_clean))
                    continue
        
        # Fleet guidance
        if any(kw in sent_lower for kw in ['aircraft deliver', 'fleet', 'new aircraft']):
            if any(fwd in sent_lower for fwd in ['expect', 'plan', 'will', 'forecast', 'anticipate', '2027']):
                matches.append(('Fleet Guidance', sent_clean))
                continue
    
    return matches[:10]

def verify_all_carriers():
    """Verify guidance from all Q3 earnings filings."""
    print("FINAL Q3 2026 EARNINGS GUIDANCE VERIFICATION")
    print("="*80)
    print("Reading EX-99.x exhibits from index.json for all carriers\\n")
    
    # Load Q3 filings
    with open('/tmp/q3_earnings_filings.json') as f:
        filings = json.load(f)
    
    verified_guidance = []
    health_alerts = []
    
    for filing in filings:
        print(f"{filing['name']} ({filing['ticker']}):")
        print(f"  8-K filed {filing['filing_date']}")
        print(f"  CIK {filing['cik']}, Accession {filing['accession']}")
        
        # Get filing index
        index_data = get_filing_index(filing['cik'], filing['accession'])
        
        if not index_data:
            health_alerts.append(f"❌ {filing['name']}: Could not fetch index.json")
            print(f"  ❌ HEALTH ALERT: Could not fetch index.json\\n")
            continue
        
        # Find all HTML documents (earnings releases, exhibits, etc.)
        exhibits = []
        directory = index_data.get('directory', {})
        items = directory.get('item', [])
        
        for item in items:
            name = item.get('name', '')
            # Skip index/metadata files, get all HTML docs
            if name.endswith('.htm') or name.endswith('.html'):
                if not name.startswith('0000') and 'index' not in name.lower() and name != 'R1.htm':
                    exhibits.append(name)
        
        if not exhibits:
            health_alerts.append(f"❌ {filing['name']}: Zero exhibit documents found (health check FAIL)")
            print(f"  ❌ HEALTH CHECK FAIL: Zero exhibit documents found\\n")
            continue
        
        print(f"  Found {len(exhibits)} exhibit document(s): {', '.join(exhibits[:3])}{' ...' if len(exhibits) > 3 else ''}")
        
        # Fetch and parse each exhibit
        carrier_guidance = []
        
        for exhibit in exhibits:
            if not any(x in exhibit.lower() for x in ['.htm', '.html', '.txt']):
                continue
            
            url, content = fetch_exhibit_document(filing['cik'], filing['accession'], exhibit)
            
            if content:
                matches = search_forward_guidance(content)
                
                if matches:
                    print(f"  ✓ {exhibit}: Found {len(matches)} guidance statement(s)")
                    for category, quote in matches:
                        carrier_guidance.append({
                            'airline': filing['name'],
                            'ticker': filing['ticker'],
                            'category': category,
                            'quote': quote,
                            'source_url': url,
                            'filing_date': filing['filing_date'],
                            'document': exhibit
                        })
            elif content is None:
                print(f"  ⚠ {exhibit}: Could not fetch (HTTP non-200)")
        
        if carrier_guidance:
            verified_guidance.extend(carrier_guidance[:5])  # Top 5 per carrier
            print(f"  ✓ Verified {len(carrier_guidance)} guidance item(s) for {filing['name']}")
        else:
            print(f"  No forward guidance found in exhibits")
        
        print()
    
    # Report results
    print("="*80)
    print("VERIFICATION RESULTS")
    print("="*80)
    
    if health_alerts:
        print("\\n🚨 HEALTH ALERTS:")
        for alert in health_alerts:
            print(f"  {alert}")
        print()
    
    if not verified_guidance:
        print("\\n❌ No forward-looking capacity or pilot hiring guidance found.")
    else:
        print(f"\\n✓ Found {len(verified_guidance)} verified guidance item(s):\\n")
        
        for item in verified_guidance:
            print(f"• {item['airline']} ({item['ticker']}) - {item['category']}")
            quote_display = item['quote'] if len(item['quote']) < 200 else item['quote'][:197] + "..."
            print(f"  \\\"{quote_display}\\\"")
            print(f"  Source (200-checked): {item['source_url']}")
            print(f"  Document: {item['document']}")
            print()
    
    # Save results
    with open('/opt/cursor/artifacts/final_verified_guidance.json', 'w') as f:
        json.dump({
            'verified_guidance': verified_guidance,
            'health_alerts': health_alerts,
            'carriers_checked': len(filings),
            'carriers_with_guidance': len(set(item['ticker'] for item in verified_guidance))
        }, f, indent=2)
    
    print(f"✓ Saved results to /opt/cursor/artifacts/final_verified_guidance.json")
    
    return verified_guidance, health_alerts

if __name__ == '__main__':
    verify_all_carriers()
