"""
Regional scoring v2: Bonus index + minimums (light weight).
Minimums scoring is NOT backtested - documented as experimental.
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from pathlib import Path
import json


def normalize_minimums_score(minimums_data: List[Dict]) -> Optional[float]:
    """
    Convert minimums to a 0-100 score (lower minimums = hotter).
    NOT BACKTESTED - this is a new heuristic.
    
    Logic:
    - Total time requirements: 1500 (ATP) = baseline 50
    - Lower TT (1250, 1000, 750, 500) = hotter (higher score)
    - Higher TT (above 1500) or no data = colder (lower score)
    - If no minimums data for any carrier, return None
    
    Returns:
        Score 0-100, or None if insufficient data
    """
    if not minimums_data:
        return None
    
    # Extract total time requirements
    tt_values = []
    for carrier_mins in minimums_data:
        if isinstance(carrier_mins, dict) and 'total_time' in carrier_mins:
            tt_values.append(carrier_mins['total_time'])
    
    if not tt_values:
        return None
    
    # Median TT requirement across carriers
    median_tt = np.median(tt_values)
    
    # Score: 1500 TT = 50, lower is hotter, higher is colder
    # 500 TT = 90 (very hot)
    # 750 TT = 75
    # 1000 TT = 65
    # 1250 TT = 55
    # 1500 TT (ATP) = 50 (neutral)
    # 2000 TT = 35
    # 2500+ TT = 20 (cold)
    
    if median_tt <= 500:
        score = 90.0
    elif median_tt <= 750:
        score = 75.0
    elif median_tt <= 1000:
        score = 65.0
    elif median_tt <= 1250:
        score = 55.0
    elif median_tt <= 1500:
        score = 50.0
    elif median_tt <= 2000:
        score = 35.0
    else:
        score = 20.0
    
    return score


def score_regionals_v2(
    bonus_data: List[Dict],
    minimums_data: List[Dict],
    historical_bonus_df: Optional[pd.DataFrame] = None,
    bonus_weight: float = 0.85,
    minimums_weight: float = 0.15
) -> Dict:
    """
    Score regionals: bonus index (primary) + minimums (light weight).
    
    Args:
        bonus_data: List of {carrier, bonus, ...} dicts from live fetch
        minimums_data: List of {carrier, minimums: {total_time, ...}, ...} dicts
        historical_bonus_df: Historical bonus data for expanding percentile
        bonus_weight: Weight for bonus index (default 0.85)
        minimums_weight: Weight for minimums (default 0.15)
    
    Returns:
        Dict with score, components, n_carriers, insufficient_data flag
    """
    # Extract bonuses (prioritize fo_sign_on and cadet, exclude DEC)
    bonuses = []
    for d in bonus_data:
        # v3 format: fo_sign_on_bonus or cadet_bonus (not dec_captain_bonus)
        if d.get('fo_sign_on_bonus'):
            bonuses.append(d['fo_sign_on_bonus'])
        elif d.get('cadet_bonus'):
            bonuses.append(d['cadet_bonus'])
        # Fallback to old format
        elif d.get('bonus') is not None:
            bonuses.append(d['bonus'])
    
    # Insufficient data check
    if len(bonuses) < 3:
        return {
            'score': None,
            'insufficient_data': True,
            'n_carriers_with_bonus': len(bonuses),
            'n_carriers_total': len(bonus_data),
            'bonus_index_k': None,
            'bonus_score': None,
            'minimums_score': None,
            'reason': f'Only {len(bonuses)} carriers posting bonuses (need ≥3 for reliable score)'
        }
    
    # Bonus index: median of posted bonuses
    current_bonus = np.median(bonuses)
    
    # Bonus score: expanding percentile
    if historical_bonus_df is not None:
        # Build expanding history including current
        hist_values = historical_bonus_df[historical_bonus_df > 0].dropna().values
        all_values = np.append(hist_values, current_bonus)
        
        if len(all_values) >= 18:
            bonus_score = 100 * np.mean(all_values[:-1] < current_bonus)
        else:
            bonus_score = None  # Not enough history
    else:
        # No history: just use current as 50th percentile
        bonus_score = 50.0
    
    # Minimums score
    minimums_score = normalize_minimums_score(minimums_data)
    
    # Combined score
    if bonus_score is not None and minimums_score is not None:
        score = bonus_score * bonus_weight + minimums_score * minimums_weight
    elif bonus_score is not None:
        score = bonus_score  # Fall back to bonus only
    elif minimums_score is not None:
        score = minimums_score  # Fall back to minimums only (rare)
    else:
        score = None
    
    return {
        'score': round(score, 1) if score is not None else None,
        'insufficient_data': False,
        'n_carriers_with_bonus': len(bonuses),
        'n_carriers_total': len(bonus_data),
        'bonus_index_k': round(current_bonus / 1000, 1) if current_bonus else None,
        'bonus_score': round(bonus_score, 1) if bonus_score is not None else None,
        'minimums_score': round(minimums_score, 1) if minimums_score is not None else None,
        'bonus_weight': bonus_weight,
        'minimums_weight': minimums_weight
    }


def load_live_regionals_json(path: Path) -> tuple:
    """Load live regionals JSON and extract bonus/minimums data."""
    data = json.loads(path.read_text())
    
    bonus_data = []
    minimums_data = []
    
    for carrier_key, carrier in data.get('carriers', {}).items():
        if not carrier.get('fetch_success'):
            continue
        
        bonus_data.append({
            'carrier': carrier['carrier'],
            'code': carrier['code'],
            'bonus': carrier.get('bonus'),  # Old format
            'fo_sign_on_bonus': carrier.get('fo_sign_on_bonus'),  # v3
            'cadet_bonus': carrier.get('cadet_bonus')  # v3
        })
        
        minimums_data.append({
            'carrier': carrier['carrier'],
            'code': carrier['code'],
            'minimums': carrier.get('minimums', {})
        })
    
    return bonus_data, minimums_data


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    
    from data_loader import load_historical_bonuses
    
    # Load live data
    live_path = Path(__file__).parent.parent / 'data' / 'snapshots' / 'live_regionals_20261127.json'
    if not live_path.exists():
        print("ERROR: Run fetch_live_regionals.py first")
        sys.exit(1)
    
    bonus_data, minimums_data = load_live_regionals_json(live_path)
    
    # Load historical for expanding percentile
    historical = load_historical_bonuses()
    historical_median = historical.median(axis=1)
    
    # Score
    result = score_regionals_v2(bonus_data, minimums_data, historical_median)
    
    print("=== Regionals Score v2 ===")
    print(json.dumps(result, indent=2))
    
    if result['insufficient_data']:
        print(f"\n⚠️  INSUFFICIENT DATA: {result['reason']}")
    else:
        print(f"\n✓ Score: {result['score']}")
        print(f"  Bonus component: {result['bonus_score']} (weight {result['bonus_weight']})")
        print(f"  Minimums component: {result['minimums_score']} (weight {result['minimums_weight']})")
        print(f"  Carriers posting bonuses: {result['n_carriers_with_bonus']}/{result['n_carriers_total']}")
