"""
Final backtest with cleaned data and 10% guidance weight.
Scale other M3 weights proportionally to 90%.
Drop guidance component if <3 carriers have guidance.
"""
import pandas as pd
import numpy as np
import json

# Fleet sizes (2026)
FLEET_WEIGHTS = {
    'AAL': 950,
    'DAL': 1050,
    'UAL': 850,
    'LUV': 800,
    'ALK': 350,
    'JBLU': 300
}

# Original M3 weights (sum to 1.0)
M3_WEIGHTS_ORIGINAL = {
    'yoy': 0.3,
    'mom3': 0.3,
    'fyoy': 0.2,
    'fmom3': 0.2
}

# Scaled to 90% (guidance gets 10%)
M3_WEIGHTS_SCALED = {k: v * 0.90 for k, v in M3_WEIGHTS_ORIGINAL.items()}
GUIDANCE_WEIGHT = 0.10

def parse_capacity_number(quote):
    """Extract numeric capacity growth."""
    if not quote or pd.isna(quote):
        return None
    
    import re
    quote_lower = quote.lower()
    
    # Flat
    if 'flat capacity' in quote_lower or 'flat to' in quote_lower:
        return 0.0
    
    # Range: "3% to 4%"
    range_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:%|percent)\s*(?:to|and)\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if range_match:
        low = float(range_match.group(1))
        high = float(range_match.group(2))
        return (low + high) / 2
    
    # Single number
    single_match = re.search(r'(?:grow|growth|increase|up|expand)(?:ing|s)?\s+(?:approximately|about|roughly)?\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if single_match:
        return float(single_match.group(1))
    
    # Decline
    decline_match = re.search(r'(?:decline|down|decrease|reduc)(?:e|ing|s|tion)?\s+(?:approximately|about|roughly)?\s*(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if decline_match:
        return -float(decline_match.group(1))
    
    # Less than
    less_match = re.search(r'less than\s+(\d+(?:\.\d+)?)\s*(?:%|percent)', quote_lower)
    if less_match:
        return float(less_match.group(1)) * 0.7
    
    # Fuzzy descriptors
    if 'low-single-digit' in quote_lower or 'low single digit' in quote_lower:
        return 2.0
    if 'mid-single-digit' in quote_lower or 'mid single digit' in quote_lower:
        return 5.0
    if 'high-single-digit' in quote_lower or 'high single digit' in quote_lower:
        return 8.0
    if 'low-double-digit' in quote_lower or 'low double digit' in quote_lower:
        return 12.0
    if 'mid-double-digit' in quote_lower or 'mid double digit' in quote_lower:
        return 15.0
    
    return None

def compute_guidance_component(df, quarter_str, min_carriers=3):
    """
    Compute guidance component for a quarter.
    Returns (component_value, num_carriers, available) tuple.
    If <min_carriers have guidance, returns (None, num, False).
    """
    quarter_data = df[df['quarter'] == quarter_str]
    quarter_data = quarter_data[quarter_data['guidance_found'] == True].copy()
    
    if len(quarter_data) < min_carriers:
        return None, len(quarter_data), False
    
    # Parse capacity numbers
    quarter_data['capacity_pct'] = quarter_data['quote'].apply(parse_capacity_number)
    quarter_data = quarter_data[quarter_data['capacity_pct'].notna()]
    
    if len(quarter_data) < min_carriers:
        return None, len(quarter_data), False
    
    # Fleet-weighted average
    total_fleet = sum(FLEET_WEIGHTS[t] for t in quarter_data['ticker'])
    weighted_capacity = sum(
        row['capacity_pct'] * FLEET_WEIGHTS[row['ticker']] / total_fleet
        for _, row in quarter_data.iterrows()
    )
    
    # 10-year trailing history for percentile
    year, q = quarter_str.split('-')
    year = int(year)
    
    historical_values = []
    for y in range(year - 10, year + 1):
        for qq in range(1, 5):
            hist_quarter = f"{y}-Q{qq}"
            if hist_quarter >= quarter_str:
                break
            
            hist_data = df[df['quarter'] == hist_quarter]
            hist_data = hist_data[hist_data['guidance_found'] == True].copy()
            
            if len(hist_data) < min_carriers:
                continue
            
            hist_data['capacity_pct'] = hist_data['quote'].apply(parse_capacity_number)
            hist_data = hist_data[hist_data['capacity_pct'].notna()]
            
            if len(hist_data) < min_carriers:
                continue
            
            hist_total_fleet = sum(FLEET_WEIGHTS[t] for t in hist_data['ticker'])
            hist_weighted = sum(
                row['capacity_pct'] * FLEET_WEIGHTS[row['ticker']] / hist_total_fleet
                for _, row in hist_data.iterrows()
            )
            
            historical_values.append(hist_weighted)
    
    if len(historical_values) < 5:  # Need at least 5 historical points
        return None, len(quarter_data), False
    
    # Compute percentile
    rank = sum(1 for v in historical_values if v < weighted_capacity)
    percentile = 100 * rank / len(historical_values)
    
    return percentile, len(quarter_data), True

def backtest_final():
    """Final backtest with cleaned data and 10% guidance weight."""
    print("FINAL BACKTEST: 10% Guidance Component (Cleaned Data)")
    print("=" * 80)
    
    # Load cleaned data
    df = pd.read_csv('/opt/cursor/artifacts/capacity_guidance_history_2015_2026_cleaned.csv')
    
    # Load current M3
    try:
        with open('/workspace/site/public/data/latest.json') as f:
            current_data = json.load(f)
            current_m3_score = current_data['majors']['score']
    except:
        current_m3_score = 17.4
    
    print(f"\nCurrent M3 Score (baseline): {current_m3_score:.1f}")
    print(f"\nM3 weights scaled to 90%: {M3_WEIGHTS_SCALED}")
    print(f"Guidance weight: {GUIDANCE_WEIGHT}")
    print(f"Minimum carriers required: 3")
    
    # Test all quarters
    all_quarters = sorted(df['quarter'].unique())
    
    results = []
    
    for quarter in all_quarters:
        guidance_pctl, num_carriers, available = compute_guidance_component(df, quarter)
        
        # M3 baseline (use current as proxy)
        m3_baseline = current_m3_score
        
        if available:
            # With guidance: scale M3 to 90%, add 10% guidance
            final_score = m3_baseline * 0.90 + guidance_pctl * 0.10
        else:
            # Without guidance: renormalize M3 to 100%
            final_score = m3_baseline  # (already at 100%)
        
        results.append({
            'quarter': quarter,
            'num_carriers_with_guidance': num_carriers,
            'guidance_available': available,
            'guidance_percentile': guidance_pctl if available else None,
            'm3_baseline': m3_baseline,
            'final_score': final_score,
            'delta': final_score - m3_baseline if available else 0.0
        })
    
    results_df = pd.DataFrame(results)
    
    # Save
    output_path = '/opt/cursor/artifacts/guidance_backtest_final.csv'
    results_df.to_csv(output_path, index=False)
    
    # Summary
    print(f"\n{'='*80}")
    print("BACKTEST RESULTS")
    print("=" * 80)
    
    total_quarters = len(results_df)
    with_guidance = results_df['guidance_available'].sum()
    hit_rate = 100 * with_guidance / total_quarters
    
    print(f"\nTotal quarters: {total_quarters}")
    print(f"Quarters with guidance (≥3 carriers): {with_guidance} ({hit_rate:.1f}%)")
    print(f"Quarters without guidance: {total_quarters - with_guidance}")
    
    # Recent quarters
    recent = results_df.tail(10)
    
    print(f"\n{'='*80}")
    print("RECENT QUARTERS (Last 10)")
    print("=" * 80)
    
    for _, row in recent.iterrows():
        status = "✓" if row['guidance_available'] else "✗"
        carriers = int(row['num_carriers_with_guidance'])
        
        if row['guidance_available']:
            print(f"\n{row['quarter']}: {status} {carriers} carriers")
            print(f"  Guidance percentile: {row['guidance_percentile']:.1f}")
            print(f"  M3 baseline: {row['m3_baseline']:.1f}")
            print(f"  Final score: {row['final_score']:.1f} (Δ {row['delta']:+.1f})")
        else:
            print(f"\n{row['quarter']}: {status} {carriers} carriers (guidance unavailable, M3 only)")
    
    # Current quarter
    current = results_df[results_df['quarter'] == '2026-Q3']
    
    print(f"\n{'='*80}")
    print("CURRENT QUARTER (2026-Q3)")
    print("=" * 80)
    
    if len(current) > 0:
        row = current.iloc[0]
        
        if row['guidance_available']:
            print(f"\n✓ Guidance available ({int(row['num_carriers_with_guidance'])} carriers)")
            print(f"\nGuidance percentile: {row['guidance_percentile']:.1f}")
            print(f"\nScoring:")
            print(f"  M3 baseline (100%):  {row['m3_baseline']:.1f}")
            print(f"  M3 scaled (90%):     {row['m3_baseline'] * 0.90:.1f}")
            print(f"  Guidance (10%):      {row['guidance_percentile'] * 0.10:.1f}")
            print(f"  Final Majors score:  {row['final_score']:.1f}")
            print(f"  Delta from M3 alone: {row['delta']:+.1f}")
        else:
            print(f"\n✗ Guidance unavailable ({int(row['num_carriers_with_guidance'])} carriers, need ≥3)")
            print(f"  Final Majors score:  {row['final_score']:.1f} (M3 only)")
    
    print(f"\n{'='*80}")
    print(f"Saved to: {output_path}")
    
    return output_path, hit_rate, row['final_score'] if len(current) > 0 else None

if __name__ == '__main__':
    backtest_final()
