"""
Fetch Q3 2026 earnings 8-K filings (Item 2.02) for all major carriers.
"""
import requests
import json
import time

USER_AGENT = 'V1Report derek.farmer@logifi.io'
RATE_LIMIT = 0.11  # 10 req/s = 0.1s between requests, use 0.11 for safety

CARRIERS = {
    'AAL': {'name': 'American Airlines', 'cik': '0000004515'},
    'DAL': {'name': 'Delta Air Lines', 'cik': '0000027904'},
    'UAL': {'name': 'United Airlines', 'cik': '0000100517'},
    'LUV': {'name': 'Southwest Airlines', 'cik': '0000092380'},
    'ALK': {'name': 'Alaska Air Group', 'cik': '0000766421'},
    'JBLU': {'name': 'JetBlue Airways', 'cik': '0001158463'},
}

def get_q3_2026_earnings_8k(cik, carrier_name):
    """Find Q3 2026 earnings 8-K (Item 2.02, filed mid/late Oct 2026)."""
    headers = {'User-Agent': USER_AGENT}
    
    # Get company filings (CIK must be padded to 10 digits with leading zeros)
    cik_padded = cik.zfill(10)
    url = f'https://data.sec.gov/submissions/CIK{cik_padded}.json'
    
    try:
        time.sleep(RATE_LIMIT)
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        print(f"❌ ERROR fetching {carrier_name} filings: {e}")
        return None
    
    filings = data.get('filings', {}).get('recent', {})
    forms = filings.get('form', [])
    dates = filings.get('filingDate', [])
    accessions = filings.get('accessionNumber', [])
    primary_docs = filings.get('primaryDocument', [])
    
    # Find 8-K filed in Oct 2026 (Q3 earnings - early to mid Oct)
    # Look for first 8-K in October (earnings usually first filing of month)
    for i, form in enumerate(forms):
        if form == '8-K':
            filing_date = dates[i]
            # Q3 earnings typically filed Oct 1-31
            if filing_date.startswith('2026-10-'):
                accession = accessions[i]
                primary_doc = primary_docs[i] if i < len(primary_docs) else None
                
                return {
                    'ticker': [k for k, v in CARRIERS.items() if v['cik'] == cik][0],
                    'name': carrier_name,
                    'cik': cik.replace('0000', '').lstrip('0'),
                    'accession': accession,
                    'filing_date': filing_date,
                    'primary_document': primary_doc
                }
    
    print(f"⚠️ No Q3 earnings 8-K found for {carrier_name} in Oct 2026")
    return None

if __name__ == '__main__':
    print("Fetching Q3 2026 Earnings 8-K Filings")
    print("="*80)
    
    earnings_filings = []
    
    for ticker, info in CARRIERS.items():
        print(f"\n{info['name']} ({ticker}):")
        filing = get_q3_2026_earnings_8k(info['cik'], info['name'])
        
        if filing:
            print(f"  ✓ Found: 8-K filed {filing['filing_date']}")
            print(f"    Accession: {filing['accession']}")
            print(f"    Primary doc: {filing['primary_document']}")
            earnings_filings.append(filing)
        else:
            print(f"  ❌ HEALTH CHECK ALERT: Could not find Q3 earnings 8-K")
    
    print("\n" + "="*80)
    print(f"Found {len(earnings_filings)}/6 Q3 earnings filings")
    
    # Save for verify_guidance.py
    import json
    with open('/tmp/q3_earnings_filings.json', 'w') as f:
        json.dump(earnings_filings, f, indent=2)
    
    print(f"✓ Saved to /tmp/q3_earnings_filings.json")
