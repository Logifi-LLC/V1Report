"""
Regional scoring v3: BTS EMPFTE base + bonus overlay.
Derek's feedback: bonuses are HOT-only signal; absence ≠ cold.
Base score from regional carrier headcount momentum (like Majors).
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from pathlib import Path
import json


# Regional carrier mapping (REG panel from backtest)
REGIONAL_CARRIERS = [
    'Endeavor Air Inc.',
    'Envoy Air',
    'PSA Airlines Inc.',
    'Piedmont Airlines',
    'Republic Airline',
    'SkyWest Airlines Inc.',
    'Air Wisconsin Airlines Corp',
    'GoJet Airlines, LLC d/b/a United Express',
    'Mesa Air Group',
    'Horizon Air',
    'CommutAir'
]


def filter_regional_carriers(df: pd.DataFrame) -> pd.DataFrame:
    """Filter to regional carriers using same logic as backtest."""
    # Try to match carriers by name contains
    mask = pd.Series(False, index=df.index)
    
    for carrier in REGIONAL_CARRIERS:
        # Match on first word(s) of carrier name
        carrier_parts = carrier.split()[0:2]  # First 1-2 words
        for part in carrier_parts:
            mask |= df['CARRIER_NAME'].str.contains(part, case=False, na=False)
    
    return df[mask].copy()


def apply_shutdown_filter(df: pd.DataFrame) -> pd.DataFrame:
    """
    Apply shutdown filter: exclude carriers with zero employment.
    Same as majors shutdown filter.
    """
    # Keep only months where EMPFTE > 0
    return df[df['EMPFTE'] > 0].copy()


def aggregate_regional_panel(df: pd.DataFrame) -> pd.Series:
    """
    Aggregate regional carriers to monthly sum.
    Returns Series indexed by date with total EMPFTE.
    """
    # Apply filters
    regional_df = filter_regional_carriers(df)
    regional_df = apply_shutdown_filter(regional_df)
    
    # Sum by month
    monthly = regional_df.groupby('date')['EMPFTE'].sum()
    
    return monthly.sort_index()


def calculate_momentum(series: pd.Series) -> pd.DataFrame:
    """
    Calculate YoY and 3-month momentum.
    Returns DataFrame with yoy and mom3 columns.
    """
    result = pd.DataFrame(index=series.index)
    
    # Year-over-year growth
    result['yoy'] = series.pct_change(12) * 100
    
    # 3-month momentum (compare recent 3mo avg to prior 3mo avg)
    ma_recent = series.rolling(3).mean()
    ma_prior = series.shift(3).rolling(3).mean()
    result['mom3'] = ((ma_recent - ma_prior) / ma_prior) * 100
    
    return result


def percentile_trailing_10y(series: pd.Series) -> pd.Series:
    """
    Calculate trailing 10-year percentile (120 months).
    Returns 0-100 percentile score.
    """
    result = pd.Series(index=series.index, dtype=float)
    
    for date in series.index:
        # Get trailing 10 years (120 months)
        window_start = date - pd.DateOffset(months=120)
        window = series[(series.index >= window_start) & (series.index <= date)]
        
        if len(window) < 24:  # Need at least 2 years
            result[date] = np.nan
            continue
        
        # Percentile rank
        value = series[date]
        pct = (window < value).sum() / len(window) * 100
        result[date] = pct
    
    return result


def score_regional_base(bts_df: pd.DataFrame, yoy_weight=0.3, mom3_weight=0.7) -> pd.DataFrame:
    """
    Score regional base from BTS EMPFTE momentum.
    Similar to Majors but only BTS (no FRED equivalent for regionals).
    
    Returns DataFrame with columns: empfte, yoy, mom3, yoy_pct, mom3_pct, base_score
    """
    # Aggregate regional panel
    regional_empfte = aggregate_regional_panel(bts_df)
    
    # Calculate momentum
    momentum = calculate_momentum(regional_empfte)
    
    # Calculate percentiles
    yoy_pct = percentile_trailing_10y(momentum['yoy'])
    mom3_pct = percentile_trailing_10y(momentum['mom3'])
    
    # Weighted score
    base_score = yoy_pct * yoy_weight + mom3_pct * mom3_weight
    
    # Combine into result
    result = pd.DataFrame({
        'empfte': regional_empfte,
        'yoy': momentum['yoy'],
        'mom3': momentum['mom3'],
        'yoy_pct': yoy_pct,
        'mom3_pct': mom3_pct,
        'base_score': base_score
    })
    
    return result


def calculate_bonus_boost(bonus_data: List[Dict], historical_bonus_df: Optional[pd.DataFrame] = None) -> Dict:
    """
    Calculate bonus overlay boost (additive only).
    High bonuses vs historical = positive boost.
    Zero/low bonuses = no penalty (zero boost).
    
    Returns dict with bonus_boost, bonus_index_k, n_carriers
    """
    # Extract FO/cadet bonuses (not DEC)
    bonuses = []
    for d in bonus_data:
        if d.get('fo_sign_on_bonus'):
            bonuses.append(d['fo_sign_on_bonus'])
        elif d.get('cadet_bonus'):
            bonuses.append(d['cadet_bonus'])
        elif d.get('bonus') is not None:
            bonuses.append(d['bonus'])
    
    if len(bonuses) == 0:
        return {
            'bonus_boost': 0.0,
            'bonus_index_k': None,
            'n_carriers': 0
        }
    
    # Median bonus index
    bonus_index = np.median(bonuses)
    bonus_index_k = bonus_index / 1000
    
    # Map to boost (up to +20 points when bonuses are very high)
    # Historical context: 2022 peak was ~$150k-175k
    # Current typical: $5k-40k
    # Boost formula: scale linearly from $0 to $200k → 0 to +20 points
    max_bonus = 200000  # $200k = max boost
    max_boost = 20  # +20 points max
    
    boost = min(max_boost, (bonus_index / max_bonus) * max_boost)
    
    return {
        'bonus_boost': boost,
        'bonus_index_k': bonus_index_k,
        'n_carriers': len(bonuses)
    }


def score_regionals_v3(
    bts_df: pd.DataFrame,
    bonus_data: List[Dict],
    historical_bonus_df: Optional[pd.DataFrame] = None,
    yoy_weight: float = 0.3,
    mom3_weight: float = 0.7
) -> Dict:
    """
    Score regionals v3: BTS EMPFTE base + bonus overlay.
    
    Args:
        bts_df: BTS P-1(a) DataFrame (all carriers)
        bonus_data: List of {carrier, fo_sign_on_bonus, cadet_bonus, ...} dicts
        historical_bonus_df: Optional historical bonus data (not used in v3)
        yoy_weight: Weight for YoY momentum (default 0.3 = 30%)
        mom3_weight: Weight for 3-mo momentum (default 0.7 = 70%)
    
    Returns:
        Dict with score, base_score, bonus_boost, components, etc.
    """
    # Calculate base score from BTS EMPFTE
    base_result = score_regional_base(bts_df, yoy_weight, mom3_weight)
    latest = base_result.dropna(subset=['base_score']).iloc[-1]
    
    # Calculate bonus boost
    bonus_result = calculate_bonus_boost(bonus_data, historical_bonus_df)
    
    # Final score = base + boost (clamped to 0-100)
    final_score = latest['base_score'] + bonus_result['bonus_boost']
    final_score = max(0, min(100, final_score))
    
    return {
        'score': final_score,
        'base_score': latest['base_score'],
        'bonus_boost': bonus_result['bonus_boost'],
        'yoy': latest['yoy'],
        'mom3': latest['mom3'],
        'yoy_pct': latest['yoy_pct'],
        'mom3_pct': latest['mom3_pct'],
        'yoy_weight': yoy_weight,
        'mom3_weight': mom3_weight,
        'bonus_index_k': bonus_result['bonus_index_k'],
        'n_carriers_with_bonus': bonus_result['n_carriers'],
        'empfte': latest['empfte'],
        'date': latest.name
    }


def load_live_regionals_json(path: Path) -> List[Dict]:
    """Load live regionals from v3 extraction JSON."""
    data = json.loads(path.read_text())
    
    bonus_data = []
    for carrier_key, carrier in data.get('carriers', {}).items():
        if not carrier.get('fetch_success'):
            continue
        
        bonus_data.append({
            'carrier': carrier['carrier'],
            'code': carrier['code'],
            'bonus': carrier.get('bonus'),
            'fo_sign_on_bonus': carrier.get('fo_sign_on_bonus'),
            'cadet_bonus': carrier.get('cadet_bonus')
        })
    
    return bonus_data


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    
    from data_loader import load_historical_bts
    
    # Load BTS data
    bts = load_historical_bts()
    
    # Load live regionals
    live_path = Path(__file__).parent.parent / 'data' / 'snapshots' / 'live_regionals_20261127.json'
    if not live_path.exists():
        print("ERROR: Run fetch_live_regionals.py first")
        sys.exit(1)
    
    bonus_data = load_live_regionals_json(live_path)
    
    # Score v3
    result = score_regionals_v3(bts, bonus_data)
    
    print("=== Regionals Score v3 (BTS Base + Bonus Overlay) ===")
    print(json.dumps(result, indent=2, default=str))
    
    print(f"\n✓ Final Score: {result['score']:.1f}")
    print(f"  Base (BTS EMPFTE): {result['base_score']:.1f}")
    print(f"  Bonus Boost: +{result['bonus_boost']:.1f}")
    print(f"  YoY: {result['yoy']:.1f}% (pct: {result['yoy_pct']:.1f})")
    print(f"  3-mo: {result['mom3']:.1f}% (pct: {result['mom3_pct']:.1f})")
