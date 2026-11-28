"""
Integrate the verified Q3 2026 guidance we already extracted.
Use the final_verified_guidance.json as the authoritative source.
"""
import json
import pandas as pd

# Load verified guidance
with open('/opt/cursor/artifacts/final_verified_guidance.json') as f:
    verified_data = json.load(f)

# Map filing dates to quarters
def filing_date_to_quarter(filing_date):
    """Map filing date to fiscal quarter reported."""
    year, month, day = filing_date.split('-')
    year = int(year)
    month = int(month)
    
    # Q1 earnings: April/May
    # Q2 earnings: July/August  
    # Q3 earnings: October/November
    # Q4 earnings: January/February (of next year)
    
    if month in [4, 5]:
        return f"{year}-Q1"
    elif month in [7, 8]:
        return f"{year}-Q2"
    elif month in [10, 11]:
        return f"{year}-Q3"
    elif month in [1, 2]:
        return f"{year-1}-Q4"
    else:
        return None

# Build quarter map
quarter_guidance = {}

for item in verified_data['verified_guidance']:
    quarter = filing_date_to_quarter(item['filing_date'])
    
    if not quarter:
        continue
    
    if quarter not in quarter_guidance:
        quarter_guidance[quarter] = {}
    
    ticker = item['ticker']
    
    # Keep only capacity guidance (not fleet)
    if 'capacity' not in item['category'].lower():
        continue
    
    if ticker not in quarter_guidance[quarter]:
        quarter_guidance[quarter][ticker] = item

# Show what we have
print("Verified Capacity Guidance by Quarter")
print("=" * 80)

for quarter in sorted(quarter_guidance.keys()):
    carriers = list(quarter_guidance[quarter].keys())
    print(f"\n{quarter}: {len(carriers)} carriers - {', '.join(sorted(carriers))}")
    
    for ticker in sorted(carriers):
        quote = quarter_guidance[quarter][ticker]['quote']
        quote_short = quote[:80] + '...' if len(quote) > 80 else quote
        print(f"  {ticker}: {quote_short}")

# Check 2026-Q3
print(f"\n{'='*80}")
print("2026-Q3 Details")
print("=" * 80)

if '2026-Q3' in quarter_guidance:
    carriers = quarter_guidance['2026-Q3']
    print(f"\n{len(carriers)} carriers with capacity guidance:")
    
    for ticker, item in sorted(carriers.items()):
        print(f"\n{ticker}:")
        print(f"  Quote: {item['quote'][:150]}...")
        print(f"  URL: {item['source_url']}")
else:
    print("\nNo capacity guidance for 2026-Q3")

# Save as simple lookup
output_path = '/opt/cursor/artifacts/capacity_guidance_verified_q3_2026.json'
with open(output_path, 'w') as f:
    json.dump(quarter_guidance, f, indent=2)

print(f"\nSaved to: {output_path}")
