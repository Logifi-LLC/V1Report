"""
Clean capacity guidance dataset - keep only TRUE forward capacity/ASM/seat growth guidance.
Drop revenue/PRASM/RASM/TRASM/liquidity/cash/EPS lines.
"""
import pandas as pd
import re

def is_true_capacity_guidance(quote):
    """Check if quote is genuine forward-looking capacity/ASM/seat guidance."""
    if not quote or pd.isna(quote):
        return False
    
    quote_lower = quote.lower()
    
    # EXCLUDE: Revenue metrics (not capacity)
    if any(rev in quote_lower for rev in [
        'prasm', 'rasm', 'trasm', 'unit revenue', 'passenger revenue per',
        'revenue per available seat mile', 'total revenue per'
    ]):
        return False
    
    # EXCLUDE: Liquidity/cash/financial guidance
    if any(fin in quote_lower for fin in [
        'liquidity', 'cash', 'billion of total available', 
        'short-term investments', 'revolving credit', 
        'free cash flow', 'capex', 'capital expenditure'
    ]):
        return False
    
    # EXCLUDE: EPS/earnings guidance
    if any(eps in quote_lower for eps in [
        'earnings per share', 'eps', 'adjusted earnings', 'diluted share',
        'pre-tax profit', 'pre-tax margin', 'operating margin', 'ebitda'
    ]):
        return False
    
    # EXCLUDE: Cost metrics (CASM, etc.)
    if 'casm' in quote_lower and 'asm' not in quote_lower.replace('casm', ''):
        return False
    
    # EXCLUDE: Generic traffic reports without forward guidance
    if 'reported' in quote_lower and 'traffic' in quote_lower and 'expect' not in quote_lower and 'forecast' not in quote_lower:
        return False
    
    # EXCLUDE: Legal boilerplate
    if any(legal in quote_lower for legal in [
        'underwriters', 'paying agent', 'wilmington trust', 'forward-looking statements',
        'securities act', 'exchange act', 'cautionary statement'
    ]):
        return False
    
    # MUST HAVE: Capacity keyword
    if not any(cap in quote_lower for cap in [
        'capacity', 'asm', 'asms', 'available seat mile', 'seat mile', 'seats'
    ]):
        return False
    
    # MUST HAVE: Forward-looking OR growth language
    has_forward = any(fwd in quote_lower for fwd in [
        'expect', 'expects', 'forecast', 'outlook', 'anticipate', 'plan', 
        'guidance', 'fourth quarter', 'full year', 'next quarter',
        '2015', '2016', '2017', '2018', '2019', '2020', '2021', 
        '2022', '2023', '2024', '2025', '2026', '2027'
    ])
    
    has_growth = any(grw in quote_lower for grw in [
        'grow', 'growth', 'increase', 'up', 'down', 'flat', 
        'decline', 'decrease', 'percent', '%'
    ])
    
    if not (has_forward or has_growth):
        return False
    
    # SPECIAL CASE: Historical traffic reports (not guidance)
    if re.search(r'(january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{4}\s+(traffic|capacity)', quote_lower):
        # Check if it's just reporting past results
        if 'expect' not in quote_lower and 'forecast' not in quote_lower and 'plan' not in quote_lower:
            return False
    
    return True

def clean_dataset():
    """Clean the guidance dataset."""
    print("Cleaning Capacity Guidance Dataset")
    print("=" * 80)
    
    # Load original
    df = pd.read_csv('/opt/cursor/artifacts/capacity_guidance_history_2015_2026.csv')
    
    print(f"\nOriginal dataset: {len(df)} rows")
    print(f"Rows marked as guidance_found=True: {df['guidance_found'].sum()}")
    
    # Clean: set guidance_found=False for non-capacity guidance
    df['is_true_capacity'] = df['quote'].apply(is_true_capacity_guidance)
    
    # Update guidance_found
    df['guidance_found'] = df['guidance_found'] & df['is_true_capacity']
    
    print(f"\nAfter cleaning:")
    print(f"Rows with TRUE capacity guidance: {df['guidance_found'].sum()}")
    
    # Show examples of removed quotes
    removed = df[(df['is_true_capacity'] == False) & (df['quote'].notna())]
    
    if len(removed) > 0:
        print(f"\nExample removed quotes (non-capacity guidance):")
        for i, row in removed.head(10).iterrows():
            quote_preview = row['quote'][:100] + '...' if len(str(row['quote'])) > 100 else row['quote']
            print(f"  {row['ticker']} {row['quarter']}: {quote_preview}")
    
    # Save cleaned dataset
    df_clean = df.drop(columns=['is_true_capacity'])
    output_path = '/opt/cursor/artifacts/capacity_guidance_history_2015_2026_cleaned.csv'
    df_clean.to_csv(output_path, index=False)
    
    print(f"\n{'='*80}")
    print("CLEANED DATASET SUMMARY")
    print("=" * 80)
    
    print(f"\nTotal quarters: {len(df)}")
    print(f"True capacity guidance: {df['guidance_found'].sum()} ({100*df['guidance_found'].sum()/len(df):.1f}%)")
    
    print(f"\nBy carrier:")
    for ticker in sorted(df['ticker'].unique()):
        carrier_df = df[df['ticker'] == ticker]
        found = carrier_df['guidance_found'].sum()
        total = len(carrier_df)
        print(f"  {ticker}: {found}/{total} ({100*found/total:.1f}%)")
    
    print(f"\nSaved to: {output_path}")
    
    return output_path

if __name__ == '__main__':
    clean_dataset()
