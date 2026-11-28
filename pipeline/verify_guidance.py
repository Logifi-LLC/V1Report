"""
Verify guidance draft against actual SEC filings.
Extract verbatim quotes only - no invented content.
"""
import requests
import re
from bs4 import BeautifulSoup
import time

USER_AGENT = 'V1Report/1.0 (contact@logifi.app) Research Bot'

def get_filing_documents(cik, accession):
    """Get list of documents in a filing."""
    headers = {'User-Agent': USER_AGENT}
    accession_no_dash = accession.replace('-', '')
    
    # Get filing index
    index_url = f'https://www.sec.gov/cgi-bin/viewer?action=view&cik={cik}&accession_number={accession}&xbrl_type=v'
    
    # Try to get primary document
    # For 10-Q, usually the .htm file
    # For 8-K, the main filing document
    
    # Build base URL
    base_url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dash}/'
    
    # Common patterns for primary documents
    possible_docs = [
        f'{accession}.htm',
        f'{accession}.txt',
        f'ual-{accession.split("-")[2]}.htm',  # UAL pattern
        f'dal-{accession.split("-")[2]}.htm',  # DAL pattern
    ]
    
    for doc in possible_docs:
        url = base_url + doc
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                return url, resp.text
        except:
            pass
    
    return None, None

def search_pilot_hiring(text, filing_type, airline):
    """Search for pilot hiring mentions in filing text."""
    if not text:
        return []
    
    # Remove HTML tags
    soup = BeautifulSoup(text, 'html.parser')
    clean_text = soup.get_text()
    
    # Search for pilot/hiring keywords
    keywords = [
        'pilot', 'hiring', 'recruitment', 'staffing', 'capacity',
        'ASM', 'available seat mile', 'fleet growth', 'new hire'
    ]
    
    # Split into sentences
    sentences = re.split(r'[.!?]+', clean_text)
    
    matches = []
    for sent in sentences:
        sent_clean = sent.strip()
        if len(sent_clean) < 20 or len(sent_clean) > 500:
            continue
        
        # Check if mentions pilot-related topics
        sent_lower = sent_clean.lower()
        if any(kw in sent_lower for kw in keywords):
            # Additional filter: must mention pilot/hiring together or capacity
            if ('pilot' in sent_lower and ('hire' in sent_lower or 'recruit' in sent_lower or 'staff' in sent_lower)) or \
               ('capacity' in sent_lower and ('growth' in sent_lower or 'expansion' in sent_lower)):
                matches.append(sent_clean)
    
    return matches[:5]  # Return top 5 matches

def verify_guidance():
    """Verify guidance against actual filings."""
    print("GUIDANCE VERIFICATION")
    print("="*80)
    print("Checking actual SEC EDGAR filings for pilot hiring statements...")
    print()
    
    filings_to_check = [
        {
            'ticker': 'UAL',
            'name': 'United Airlines',
            'cik': '100517',
            'accession': '0000100517-26-000186',
            'form': '10-Q',
            'filing_date': '2026-10-21'
        },
        {
            'ticker': 'DAL',
            'name': 'Delta Air Lines',
            'cik': '27904',
            'accession': '0001193125-26-451940',
            'form': '8-K',
            'filing_date': '2026-11-06'
        },
    ]
    
    verified_guidance = []
    
    for filing in filings_to_check:
        print(f"\\n{filing['name']} ({filing['ticker']}):")
        print(f"  Form: {filing['form']} filed {filing['filing_date']}")
        print(f"  Accession: {filing['accession']}")
        
        url, content = get_filing_documents(filing['cik'], filing['accession'])
        
        if not url:
            print(f"  ⚠ Could not retrieve filing document")
            print(f"  Filing index: https://www.sec.gov/cgi-bin/viewer?action=view&cik={filing['cik']}&accession_number={filing['accession']}")
            continue
        
        print(f"  Document URL: {url}")
        
        # Search for pilot hiring mentions
        matches = search_pilot_hiring(content, filing['form'], filing['name'])
        
        if matches:
            print(f"  ✓ Found {len(matches)} relevant mentions:")
            for i, match in enumerate(matches, 1):
                # Truncate if too long
                display = match if len(match) < 200 else match[:197] + "..."
                print(f"    {i}. \"{display}\"")
            
            # Use first match as guidance
            verified_guidance.append({
                'airline': filing['name'],
                'quote': matches[0],
                'source_url': url,
                'filing_date': filing['filing_date'],
                'form': filing['form']
            })
        else:
            print(f"  ✗ No pilot hiring statements found in this filing")
        
        time.sleep(0.2)  # Rate limit
    
    print("\\n" + "="*80)
    print("VERIFIED GUIDANCE (verbatim quotes only):")
    print("="*80)
    
    if not verified_guidance:
        print("\\n⚠ No pilot hiring guidance found in checked filings.")
        print("Recommendation: Keep tile as 'Awaiting first approved update' until")
        print("filings with explicit pilot hiring statements are available.")
    else:
        for item in verified_guidance:
            print(f"\\n• {item['airline']}:")
            print(f"  Quote: \"{item['quote']}\"")
            print(f"  Source: {item['source_url']}")
            print(f"  Filed: {item['filing_date']} ({item['form']})")
    
    return verified_guidance

if __name__ == '__main__':
    verify_guidance()
