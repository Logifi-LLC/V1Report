"""
Unified regional scoring - constant-panel approach.
Excludes carrier's final 6 months before shutdown from comparisons.
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional
import sys
from pathlib import Path
_pipeline = Path(__file__).parent
if str(_pipeline) not in sys.path:
    sys.path.insert(0, str(_pipeline))
from scoring_core import panel, REG, shutdown_filter, pct_trailing

def detect_shutdowns(reg_panel: pd.DataFrame) -> Dict[str, pd.Timestamp]:
    """Detect when each carrier shut down (last non-zero month)."""
    shutdowns = {}
    for carrier in reg_panel.columns:
        non_zero = reg_panel[carrier][reg_panel[carrier] > 0]
        if len(non_zero) > 0 and non_zero.index[-1] < reg_panel.index[-1]:
            shutdowns[carrier] = non_zero.index[-1]
    return shutdowns

def constant_panel_pct_change(reg_panel: pd.DataFrame, shutdowns: Dict, k: int) -> pd.Series:
    """
    Constant-panel percent change excluding final 6 months before shutdown.
    Only includes carriers reporting in both months and not shutting down.
    """
    result = pd.Series(index=reg_panel.index, dtype=float)
    
    for i, current_date in enumerate(reg_panel.index):
        if i < k:
            continue
            
        past_date = reg_panel.index[i - k]
        
        # For each carrier, check if valid for comparison
        valid_carriers = []
        for carrier in reg_panel.columns:
            current_val = reg_panel.loc[current_date, carrier]
            past_val = reg_panel.loc[past_date, carrier]
            
            # Both must be non-null and positive
            if pd.isna(current_val) or pd.isna(past_val) or current_val <= 0 or past_val <= 0:
                continue
            
            # Exclude final 6 months before shutdown
            if carrier in shutdowns:
                shutdown_date = shutdowns[carrier]
                if current_date >= shutdown_date - pd.DateOffset(months=6):
                    continue
            
            valid_carriers.append(carrier)
        
        if len(valid_carriers) == 0:
            continue
        
        # Sum over valid carriers
        current_sum = reg_panel.loc[current_date, valid_carriers].sum()
        past_sum = reg_panel.loc[past_date, valid_carriers].sum()
        
        if past_sum > 0:
            result[current_date] = (current_sum / past_sum - 1) * 100
    
    return result

def constant_panel_mom3(reg_panel: pd.DataFrame, shutdowns: Dict) -> pd.Series:
    """3-month momentum with constant panel."""
    # Get 3-month rolling means
    reg_3m = reg_panel.rolling(3, min_periods=3).mean()
    
    # Apply constant-panel pct change to the rolling means
    return constant_panel_pct_change(reg_3m, shutdowns, 3)

def score_regionals_base_unified(bts_df: pd.DataFrame, 
                                   yoy_weight=0.3, mom3_weight=0.7,
                                   trailing_window=120) -> pd.DataFrame:
    """Score regional base using constant-panel unified method."""
    # Create panel
    reg_panel = panel(bts_df, REG, 'EMPFTE')
    
    # Apply shutdown filter
    reg_filtered = shutdown_filter(reg_panel)
    
    # Detect shutdowns
    shutdowns = detect_shutdowns(reg_filtered)
    
    # Constant-panel momentum
    yoy = constant_panel_pct_change(reg_filtered, shutdowns, 12)
    mom3_val = constant_panel_mom3(reg_filtered, shutdowns)
    
    # Percentiles
    yoy_pct = pct_trailing(yoy, win=trailing_window, minp=60)
    mom3_pct = pct_trailing(mom3_val, win=trailing_window, minp=60)
    
    # Score
    base_score = yoy_pct * yoy_weight + mom3_pct * mom3_weight
    
    # EMPFTE total
    empfte_total = reg_filtered.sum(axis=1, min_count=1)
    
    return pd.DataFrame({
        'empfte': empfte_total,
        'yoy': yoy,
        'mom3': mom3_val,
        'yoy_pct': yoy_pct,
        'mom3_pct': mom3_pct,
        'base_score': base_score
    })

def calculate_bonus_boost(bonus_data: List[Dict], historical_bonus_df: Optional[pd.DataFrame] = None) -> Dict:
    """Calculate bonus overlay boost."""
    bonuses = []
    for d in bonus_data:
        if d.get('fo_sign_on_bonus'):
            bonuses.append(d['fo_sign_on_bonus'])
        elif d.get('cadet_bonus'):
            bonuses.append(d['cadet_bonus'])
        elif d.get('bonus') and d.get('bonus_type') in ['fo_sign_on', 'cadet', 'FO Sign-on', 'Cadet']:
            bonuses.append(d['bonus'])
    
    if len(bonuses) == 0:
        return {'bonus_boost': 0.0, 'bonus_index_k': None, 'n_carriers': 0}
    
    bonus_index = np.median(bonuses)
    boost = min(20, (bonus_index / 200000) * 20)
    
    return {
        'bonus_boost': boost,
        'bonus_index_k': bonus_index / 1000,
        'n_carriers': len(bonuses)
    }

def score_regionals_unified(bts_df: pd.DataFrame, bonus_data: List[Dict],
                             historical_bonus_df: Optional[pd.DataFrame] = None,
                             yoy_weight: float = 0.3, mom3_weight: float = 0.7,
                             trailing_window: int = 120) -> Dict:
    """Score regionals using unified constant-panel method."""
    base_df = score_regionals_base_unified(bts_df, yoy_weight, mom3_weight, trailing_window)
    latest = base_df.iloc[-1]
    bonus_result = calculate_bonus_boost(bonus_data, historical_bonus_df)
    
    return {
        'score': latest['base_score'] + bonus_result['bonus_boost'],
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
        'empfte': latest['empfte']
    }

if __name__ == '__main__':
    bts_raw = pd.read_csv('/workspace/data/historical/p1a.csv')
    bts_raw['date'] = pd.to_datetime(bts_raw[['YEAR', 'MONTH']].assign(DAY=1))
    
    # Compare simple vs constant-panel
    reg_panel = panel(bts_raw, REG, 'EMPFTE')
    reg_filtered = shutdown_filter(reg_panel)
    empfte_total = reg_filtered.sum(axis=1, min_count=1)
    
    # Simple aggregated
    yoy_simple = empfte_total.pct_change(12) * 100
    
    # Constant-panel
    result_df = score_regionals_base_unified(bts_raw)
    
    dates = [('2019-12-01', '2019'), ('2020-04-01', '2020'), ('2022-06-01', 'Jun 2022'),
             ('2024-06-01', '2024'), ('2025-12-01', '2025'), ('2026-09-01', 'Latest')]
    
    print("COMPARISON: Simple Aggregated vs Constant-Panel")
    print("="*80)
    print(f"{'Date':<12} {'Simple YoY':<12} {'Constant YoY':<12} {'Simple Score':<12} {'Constant Score':<12}")
    print("-"*80)
    
    for date_str, label in dates:
        d = pd.Timestamp(date_str)
        if d in yoy_simple.index and d in result_df.index:
            s_yoy = yoy_simple[d]
            c_yoy = result_df.loc[d, 'yoy']
            s_score = "N/A"  # Would need to calc percentiles
            c_score = result_df.loc[d, 'base_score']
            print(f"{label:<12} {s_yoy:>11.2f}% {c_yoy:>11.2f}% {'':>11} {c_score:>11.1f}")
