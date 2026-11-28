"""
Verify guidance draft against actual SEC filings.
Extract verbatim quotes only - no invented content.
"""
import requests
import re
from bs4 import BeautifulSoup
import time

USER_AGENT = 'V1Report/1.0 (contact@logifi.app) Research Bot'

def get_filing_documents(cik, accession, form_type):
    """Get filing documents including exhibits."""
    headers = {'User-Agent': USER_AGENT}
    accession_no_dash = accession.replace('-', '')
    base_url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_no_dash}/'
    
    documents = []
    
    # For 8-K: Try to get exhibits (EX-99.1, EX-99.2 - earnings releases)
    if form_type == '8-K':
        for exhibit in ['ex99-1', 'ex991', 'ex99_1', 'd99-1', 'd991', 'ex99-2', 'ex992', 'ex99_2']:
            for ext in ['.htm', '.txt']:
                url = base_url + exhibit + ext
                try:
                    resp = requests.get(url, headers=headers, timeout=10)
                    if resp.status_code == 200:
                        documents.append(('8-K Exhibit 99.1/99.2', url, resp.text))
                        break
                except:
                    pass
    
    # For 10-Q: Get main document (includes MD&A)
    if form_type == '10-Q':
        possible_docs = [
            f'{accession}.htm',
            f'{accession.split("-")[0]}-{accession.split("-")[2]}.htm',
        ]
        
        for doc in possible_docs:
            url = base_url + doc
            try:
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code == 200:
                    documents.append(('10-Q (MD&A)', url, resp.text))
                    break
            except:
                pass
    
    # Fallback: try main document
    if not documents:
        url = base_url + f'{accession}.txt'
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                documents.append((form_type, url, resp.text))
        except:
            pass
    
    return documents

def search_pilot_hiring(text, filing_type, airline):
    """Search for pilot hiring and capacity guidance in filing text."""
    if not text:
        return []
    
    # Remove HTML tags
    soup = BeautifulSoup(text, 'html.parser')
    clean_text = soup.get_text()
    
    # Split into sentences
    sentences = re.split(r'[.!?]+', clean_text)
    
    matches = []
    for sent in sentences:
        sent_clean = ' '.join(sent.strip().split())  # Normalize whitespace
        if len(sent_clean) < 40 or len(sent_clean) > 500:
            continue
        
        sent_lower = sent_clean.lower()
        
        # Filter out junk: binary/encoded data, legal boilerplate, HTML artifacts
        if any(pattern in sent_lower for pattern in [
            'onclick', 'javascript', 'href=', 'style=', '</', '&lt;',
            'shall have the meaning', 'as defined in', 'section ',
            'whereas', 'witnesseth', 'now therefore'
        ]):
            continue
        
        # Must be mostly readable ASCII
        if sum(1 for c in sent_clean if not c.isprintable() or ord(c) > 127) > len(sent_clean) * 0.1:
            continue
        
        # Pilot hiring patterns (forward-looking only)
        if 'pilot' in sent_lower:
            if any(kw in sent_lower for kw in ['hire', 'hiring', 'recruit', 'recruiting']):
                if any(fwd in sent_lower for fwd in ['expect', 'plan', 'will', 'forecast', 'anticipate', '2026', '2027']):
                    matches.append(('pilot_hiring', sent_clean))
                    continue
        
        # Capacity guidance (forward-looking, with numbers)
        if 'capacity' in sent_lower:
            if any(kw in sent_lower for kw in ['%', 'percent', 'growth', 'increase', 'expansion']):
                if any(fwd in sent_lower for fwd in ['expect', 'plan', 'will', 'forecast', 'guidance', 'anticipate', 'outlook', '2026', '2027', 'quarter', 'year']):
                    matches.append(('capacity', sent_clean))
                    continue
        
        # ASM-specific capacity guidance
        if 'asm' in sent_lower or 'available seat mile' in sent_lower:
            if any(kw in sent_lower for kw in ['%', 'percent', 'growth', 'increase']):
                matches.append(('capacity', sent_clean))
                continue
    
    return matches[:5]  # Return top 5 quality matches

def verify_guidance():
    """Verify guidance against actual filings."""
    print("GUIDANCE VERIFICATION")
    print("="*80)
    print("Checking actual SEC EDGAR filings for pilot hiring statements...")
    print()
    
    # Check latest filings for all major carriers
    filings_to_check = [
        {'ticker': 'AAL', 'name': 'American Airlines', 'cik': '4515', 'accession': '0000006201-26-000081', 'form': '8-K', 'filing_date': '2026-11-20'},
        {'ticker': 'DAL', 'name': 'Delta Air Lines', 'cik': '27904', 'accession': '0001193125-26-451940', 'form': '8-K', 'filing_date': '2026-11-06'},
        {'ticker': 'UAL', 'name': 'United Airlines', 'cik': '100517', 'accession': '0000100517-26-000186', 'form': '10-Q', 'filing_date': '2026-10-21'},
        {'ticker': 'LUV', 'name': 'Southwest Airlines', 'cik': '92380', 'accession': '0001193125-26-443635', 'form': '8-K', 'filing_date': '2026-11-02'},
        {'ticker': 'ALK', 'name': 'Alaska Air Group', 'cik': '766421', 'accession': '0000766421-26-000112', 'form': '10-Q', 'filing_date': '2026-11-06'},
        {'ticker': 'JBLU', 'name': 'JetBlue Airways', 'cik': '1158463', 'accession': '0001558463-26-002685', 'form': '10-Q', 'filing_date': '2026-10-26'},
    ]
    
    verified_guidance = []
    
    for filing in filings_to_check:
        print(f"\\n{filing['name']} ({filing['ticker']}):")
        print(f"  Form: {filing['form']} filed {filing['filing_date']}")
        print(f"  Accession: {filing['accession']}")
        
        documents = get_filing_documents(filing['cik'], filing['accession'], filing['form'])
        
        if not documents:
            print(f"  ⚠ Could not retrieve filing documents")
            continue
        
        print(f"  Retrieved {len(documents)} document(s)")
        
        # Search all documents
        all_matches = []
        for doc_type, url, content in documents:
            matches = search_pilot_hiring(content, filing['form'], filing['name'])
            if matches:
                print(f"  ✓ {doc_type}: Found {len(matches)} relevant mentions")
                for category, quote in matches:
                    all_matches.append((category, quote, url, doc_type))
        
        if all_matches:
            # Group by category and take best quotes
            for category, quote, url, doc_type in all_matches[:3]:  # Top 3
                label = {
                    'pilot_hiring': 'Pilot Hiring',
                    'capacity': 'Capacity Guidance',
                    'fleet': 'Fleet/Aircraft Guidance'
                }.get(category, 'General')
                
                # Truncate for display
                display = quote if len(quote) < 200 else quote[:197] + "..."
                print(f"    [{label}] \"{display}\"")
                print(f"    Source: {url}")
                
                verified_guidance.append({
                    'airline': filing['name'],
                    'category': label,
                    'quote': quote,
                    'source_url': url,
                    'filing_date': filing['filing_date'],
                    'form': filing['form'],
                    'document_type': doc_type
                })
        else:
            print(f"  ✗ No pilot hiring or capacity guidance found")
        
        time.sleep(0.3)  # Rate limit
    
    print("\\n" + "="*80)
    print("VERIFIED GUIDANCE (verbatim quotes only):")
    print("="*80)
    
    if not verified_guidance:
        print("\\n⚠ No pilot hiring or capacity guidance found in checked filings.")
        print("Recommendation: Keep tile as 'Awaiting first approved update'")
    else:
        print(f"\\n✓ Found {len(verified_guidance)} verified guidance item(s):")
        for item in verified_guidance:
            print(f"\\n• {item['airline']} ({item['category']}):")
            quote_display = item['quote'] if len(item['quote']) < 300 else item['quote'][:297] + "..."
            print(f"  \"{quote_display}\"")
            print(f"  Source: {item['source_url']}")
            print(f"  Filed: {item['filing_date']} ({item['form']} - {item['document_type']})")
    
    return verified_guidance

if __name__ == '__main__':
    verify_guidance()
