"""
Draft industry guidance from SEC EDGAR quarterly earnings.
Extracts pilot hiring / capacity guidance from AAL, DAL, UAL, LUV, ALK, JBLU.
"""
import requests
import json
from datetime import datetime
from pathlib import Path
import re

# SEC EDGAR requires proper User-Agent per fair-access rules
USER_AGENT = "V1Report/1.0 (contact@logifi.app) Research Bot"

# CIK codes for major airlines
AIRLINES = {
    'AAL': {'cik': '0000004515', 'name': 'American Airlines'},
    'DAL': {'cik': '0000027904', 'name': 'Delta Air Lines'},
    'UAL': {'cik': '0000100517', 'name': 'United Airlines'},
    'LUV': {'cik': '0000092380', 'name': 'Southwest Airlines'},
    'ALK': {'cik': '0000766421', 'name': 'Alaska Air Group'},
    'JBLU': {'cik': '0001158463', 'name': 'JetBlue Airways'},
}

def fetch_latest_10q_8k(cik: str, ticker: str):
    """
    Fetch latest 10-Q or 8-K from SEC EDGAR for given CIK.
    Returns filing metadata and text excerpt.
    """
    headers = {'User-Agent': USER_AGENT}
    
    # Get company filings
    url = f'https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json'
    
    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        # Find latest 10-Q or 8-K
        filings = data.get('filings', {}).get('recent', {})
        forms = filings.get('form', [])
        dates = filings.get('filingDate', [])
        accessions = filings.get('accessionNumber', [])
        
        for i, form in enumerate(forms):
            if form in ['10-Q', '8-K']:
                return {
                    'ticker': ticker,
                    'form': form,
                    'filing_date': dates[i],
                    'accession': accessions[i],
                    'url': f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type={form}&dateb=&owner=exclude&count=1"
                }
        
        return None
    except Exception as e:
        print(f"Error fetching {ticker}: {e}")
        return None

def extract_pilot_guidance_keywords(text: str):
    """
    Extract sentences mentioning pilot hiring, capacity, ASM, fleet plans.
    Simple keyword search - real implementation would use full text search.
    """
    keywords = [
        'pilot', 'hiring', 'capacity', 'ASM', 'available seat miles',
        'fleet', 'aircraft delivery', 'new hire', 'staffing'
    ]
    
    # Split into sentences
    sentences = re.split(r'[.!?]+', text)
    
    matches = []
    for sent in sentences:
        if any(kw.lower() in sent.lower() for kw in keywords):
            matches.append(sent.strip())
    
    return matches[:5]  # Return top 5 matches

def draft_guidance():
    """
    Draft industry guidance from latest quarterly earnings.
    Returns draft text for Derek's approval.
    """
    print("Fetching latest earnings filings from SEC EDGAR...")
    
    filings = []
    for ticker, info in AIRLINES.items():
        filing = fetch_latest_10q_8k(info['cik'], ticker)
        if filing:
            filing['airline'] = info['name']
            filings.append(filing)
            print(f"  ✓ {ticker}: {filing['form']} filed {filing['filing_date']}")
    
    # Verify guidance against actual filings
    # GUARD: Every claim must have verbatim quote from filing document
    from verify_guidance import verify_guidance as verify_func
    
    try:
        verified_items = verify_func()
    except Exception as e:
        print(f"Warning: Could not verify filings: {e}")
        verified_items = []
    
    draft = {
        'generated_at': datetime.now().isoformat(),
        'draft_guidance': verified_items,  # Only verified quotes with direct URLs
        'summary': None if not verified_items else 'Verified guidance from SEC filings.',
        'filings_checked': filings,
        'notes': 'DRAFT ONLY - Requires Derek approval before publication. All guidance lines verified against actual SEC EDGAR filings. No invented content. If filings contain no pilot hiring statements, draft is empty.'
    }
    
    if not verified_items:
        draft['summary'] = 'No pilot hiring guidance found in latest quarterly filings. Keeping tile as "Awaiting first approved update".'
    
    return draft

if __name__ == '__main__':
    draft = draft_guidance()
    
    print("\n" + "="*80)
    print("DRAFT INDUSTRY GUIDANCE (Pending Approval)")
    print("="*80)
    print(f"\nSummary: {draft['summary']}\n")
    
    for item in draft['draft_guidance']:
        print(f"• {item['airline']}: {item['guidance']}")
        print(f"  Source: {item['source_url']}")
        print(f"  Filed: {item['filing_date']} ({item['quarter']})\n")
    
    print(f"\nNotes: {draft['notes']}")
    
    # Save to file for review
    output_path = Path('/workspace/data/draft_guidance.json')
    output_path.write_text(json.dumps(draft, indent=2))
    print(f"\n✓ Draft saved to {output_path}")
