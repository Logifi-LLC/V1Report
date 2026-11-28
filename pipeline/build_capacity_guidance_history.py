"""
Build historical capacity guidance dataset 2015-2026.
Extract forward-looking capacity guidance from quarterly earnings 8-Ks.
"""
import requests
import json
import time
import re
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
import pandas as pd

USER_AGENT = 'V1Report derek.farmer@logifi.io'
RATE_LIMIT = 0.11

CARRIERS = {
    'AAL': {'name': 'American Airlines', 'cik': '0000004515'},
    'DAL': {'name': 'Delta Air Lines', 'cik': '0000027904'},
    'UAL': {'name': 'United Airlines', 'cik': '0000100517'},
    'LUV': {'name': 'Southwest Airlines', 'cik': '0000092380'},
    'ALK': {'name': 'Alaska Air Group', 'cik': '0000766421'},
    'JBLU': {'name': 'JetBlue Airways', 'cik': '0001158463'}
}

# Quarters to extract: Q1 2015 through Q3 2026
QUARTERS = []
for year in range(2015, 2027):
    for q in range(1, 5):
        quarter_str = f"{year}-Q{q}"
        # Q3 2026 is the latest we have
        if year == 2026 and q > 3:
            break
        QUARTERS.append(quarter_str)

def get_submissions(cik):
    """Get all SEC submissions for a CIK."""
    url = f'https://data.sec.gov/submissions/CIK{cik}.json'
    headers = {'User-Agent': USER_AGENT}
    
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"  ERROR fetching submissions: {e}")
        return None

def find_earnings_8k(submissions, year, quarter):
    """Find the Item 2.02 earnings 8-K for a given quarter."""
    # Map quarter to month ranges
    quarter_months = {
        1: (4, 5),   # Q1 earnings released in Apr/May
        2: (7, 8),   # Q2 earnings released in Jul/Aug
        3: (10, 11), # Q3 earnings released in Oct/Nov
        4: (1, 2)    # Q4 earnings released in Jan/Feb of NEXT year
    }
    
    target_months = quarter_months[quarter]
    search_year = year if quarter < 4 else year + 1
    
    filings = submissions.get('filings', {}).get('recent', {})
    forms = filings.get('form', [])
    dates = filings.get('filingDate', [])
    accessions = filings.get('accessionNumber', [])
    primary_docs = filings.get('primaryDocument', [])
    
    for i, form in enumerate(forms):
        if form != '8-K':
            continue
        
        filing_date = dates[i]
        filing_year = int(filing_date.split('-')[0])
        filing_month = int(filing_date.split('-')[1])
        
        if filing_year != search_year:
            continue
        
        if filing_month not in target_months:
            continue
        
        # Return first match (usually the earnings release)
        return {
            'accession': accessions[i],
            'filing_date': filing_date,
            'primary_doc': primary_docs[i]
        }
    
    return None

def get_filing_index(cik, accession):
    """Get filing index.json."""
    headers = {'User-Agent': USER_AGENT}
    accession_folder = accession.replace('-', '')
    index_url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_folder}/index.json'
    
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(index_url, headers=headers, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return None

def fetch_document(cik, accession, filename):
    """Fetch document and verify 200."""
    headers = {'User-Agent': USER_AGENT}
    accession_folder = accession.replace('-', '')
    url = f'https://www.sec.gov/Archives/edgar/data/{cik}/{accession_folder}/{filename}'
    
    time.sleep(RATE_LIMIT)
    
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            return url, resp.text
        else:
            return url, None
    except Exception as e:
        return None, None

def extract_capacity_guidance(html_text):
    """Extract capacity guidance quotes from HTML."""
    if not html_text:
        return []
    
    soup = BeautifulSoup(html_text, 'html.parser')
    for script in soup(['script', 'style']):
        script.decompose()
    
    text = soup.get_text()
    sentences = re.split(r'(?<=[.!?])\s+', text)
    
    matches = []
    
    for sent in sentences:
        sent_clean = ' '.join(sent.strip().split())
        
        if len(sent_clean) < 50 or len(sent_clean) > 500:
            continue
        
        sent_lower = sent_clean.lower()
        
        # Filter junk
        if any(x in sent_lower for x in ['<', '>', '{', '}', 'function(', 'var ']):
            continue
        
        # Must have capacity keyword
        if not any(kw in sent_lower for kw in ['capacity', 'asm', 'available seat mile', 'seats']):
            continue
        
        # Must have forward-looking language
        if not any(fwd in sent_lower for fwd in ['expect', 'forecast', 'outlook', 'anticipate', 'plan', 'fourth quarter', 'full year', 'next quarter', '2015', '2016', '2017', '2018', '2019', '2020', '2021', '2022', '2023', '2024', '2025', '2026', '2027']):
            continue
        
        # Must have growth/percentage indicator
        if not any(ind in sent_lower for ind in ['%', 'percent', 'grow', 'growth', 'increase', 'decrease', 'up', 'down', 'flat', 'decline']):
            continue
        
        matches.append(sent_clean)
    
    return matches[:3]  # Top 3 per document

def build_history():
    """Build complete capacity guidance history."""
    print("Building Capacity Guidance History 2015-2026")
    print("=" * 80)
    
    all_data = []
    
    for ticker, info in CARRIERS.items():
        print(f"\n{info['name']} ({ticker}):")
        print(f"  CIK: {info['cik']}")
        
        # Get all submissions
        submissions = get_submissions(info['cik'])
        if not submissions:
            print(f"  ERROR: Could not fetch submissions")
            continue
        
        for quarter_str in QUARTERS:
            year, q = quarter_str.split('-')
            year = int(year)
            q = int(q[1])
            
            # Find earnings 8-K
            filing = find_earnings_8k(submissions, year, q)
            
            if not filing:
                print(f"  {quarter_str}: NOT FOUND")
                all_data.append({
                    'ticker': ticker,
                    'airline': info['name'],
                    'quarter': quarter_str,
                    'year': year,
                    'q': q,
                    'filing_date': None,
                    'accession': None,
                    'guidance_found': False,
                    'quote': None,
                    'source_url': None,
                    'http_status': None
                })
                continue
            
            # Get filing index
            index_data = get_filing_index(info['cik'], filing['accession'])
            
            if not index_data:
                print(f"  {quarter_str}: Index not found")
                all_data.append({
                    'ticker': ticker,
                    'airline': info['name'],
                    'quarter': quarter_str,
                    'year': year,
                    'q': q,
                    'filing_date': filing['filing_date'],
                    'accession': filing['accession'],
                    'guidance_found': False,
                    'quote': None,
                    'source_url': None,
                    'http_status': None
                })
                continue
            
            # Find HTML exhibits
            exhibits = []
            directory = index_data.get('directory', {})
            items = directory.get('item', [])
            
            for item in items:
                name = item.get('name', '')
                if name.endswith('.htm') or name.endswith('.html'):
                    if not name.startswith('0000') and 'index' not in name.lower() and name != 'R1.htm':
                        exhibits.append(name)
            
            if not exhibits:
                print(f"  {quarter_str}: No exhibits")
                all_data.append({
                    'ticker': ticker,
                    'airline': info['name'],
                    'quarter': quarter_str,
                    'year': year,
                    'q': q,
                    'filing_date': filing['filing_date'],
                    'accession': filing['accession'],
                    'guidance_found': False,
                    'quote': None,
                    'source_url': None,
                    'http_status': None
                })
                continue
            
            # Search exhibits for guidance
            found_guidance = False
            
            for exhibit in exhibits[:5]:  # Check up to 5 exhibits
                url, content = fetch_document(info['cik'], filing['accession'], exhibit)
                
                if content:
                    quotes = extract_capacity_guidance(content)
                    
                    if quotes:
                        # Take first quote
                        all_data.append({
                            'ticker': ticker,
                            'airline': info['name'],
                            'quarter': quarter_str,
                            'year': year,
                            'q': q,
                            'filing_date': filing['filing_date'],
                            'accession': filing['accession'],
                            'guidance_found': True,
                            'quote': quotes[0],
                            'source_url': url,
                            'http_status': 200
                        })
                        print(f"  {quarter_str}: ✓ Found guidance")
                        found_guidance = True
                        break
            
            if not found_guidance:
                all_data.append({
                    'ticker': ticker,
                    'airline': info['name'],
                    'quarter': quarter_str,
                    'year': year,
                    'q': q,
                    'filing_date': filing['filing_date'],
                    'accession': filing['accession'],
                    'guidance_found': False,
                    'quote': None,
                    'source_url': None,
                    'http_status': None
                })
                print(f"  {quarter_str}: No guidance found")
    
    # Save to CSV
    df = pd.DataFrame(all_data)
    csv_path = '/opt/cursor/artifacts/capacity_guidance_history_2015_2026.csv'
    df.to_csv(csv_path, index=False)
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    total_quarters = len(QUARTERS) * len(CARRIERS)
    found_count = df['guidance_found'].sum()
    coverage_pct = (found_count / total_quarters) * 100
    
    print(f"\nTotal quarters searched: {total_quarters}")
    print(f"Guidance found: {found_count} ({coverage_pct:.1f}%)")
    print(f"Missing: {total_quarters - found_count}")
    
    print(f"\nBy carrier:")
    for ticker in CARRIERS:
        carrier_df = df[df['ticker'] == ticker]
        carrier_found = carrier_df['guidance_found'].sum()
        carrier_total = len(carrier_df)
        print(f"  {ticker}: {carrier_found}/{carrier_total} ({100*carrier_found/carrier_total:.1f}%)")
    
    print(f"\nSaved to: {csv_path}")
    
    return csv_path, df

if __name__ == '__main__':
    build_history()
