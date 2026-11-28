"""
Core scoring functions ported from the backtest.
Implements M3 majors gauge and RA regional bonus index.
"""
import pandas as pd
import numpy as np
from typing import Dict, List, Optional

# Carrier merger maps from backtest
MAJ = {
    'AA': ['AA', 'US', 'HP'],
    'DL': ['DL', 'NW'],
    'UA': ['UA', 'CO'],
    'WN': ['WN', 'FL'],
    'AS': ['AS', 'VX', 'HA'],
    'B6': ['B6'],
    'NK': ['NK'],
    'F9': ['F9'],
    'G4': ['G4']
}

REG = {
    'OO': ['OO'],
    'YX': ['YX', 'S5', 'RP', 'CP', 'CP (2)'],
    '9E': ['9E', 'OH (1)', 'XJ'],
    'MQ': ['MQ'],
    'OH': ['OH'],
    'PT': ['PT'],
    'ZW': ['ZW'],
    'YV': ['YV'],
    'C5': ['C5'],
    'G7': ['G7'],
    'EV': ['EV', 'XE'],
    'QX': ['QX'],
    'XJ': ['XJ'],
    'OW': ['OW'],
    '9L': ['9L'],
    'AX': ['AX'],
    'DH': ['DH']
}


def panel(df: pd.DataFrame, groups: Dict[str, List[str]], col: str) -> pd.DataFrame:
    """
    Sum a P-1(a) column by carrier group.
    
    Args:
        df: BTS P-1(a) data with columns UNIQUE_CARRIER, date, and col
        groups: Dict mapping group names to lists of carrier codes
        col: Column to sum (e.g. 'EMPFTE')
    
    Returns:
        DataFrame with date index and columns for each group
    """
    out = {}
    for g, codes in groups.items():
        s = df[df['UNIQUE_CARRIER'].isin(codes)].groupby('date')[col].sum(min_count=1)
        out[g] = s
    return pd.DataFrame(out).sort_index()


def agg_change(x: pd.DataFrame, k: int) -> pd.Series:
    """
    Matched-sample percent change over k months.
    Only groups present and positive in both months are included.
    
    Args:
        x: DataFrame with groups as columns
        k: Number of months to look back
    
    Returns:
        Series of aggregate percent changes
    """
    a = x
    b = x.shift(k)
    ok = a.notna() & b.notna() & (b > 0)
    return (a.where(ok).sum(axis=1) / b.where(ok).sum(axis=1) - 1).where(ok.any(axis=1))


def mom3(x: pd.DataFrame) -> pd.Series:
    """
    3-month momentum: 3-month rolling mean vs prior 3-month mean.
    
    Args:
        x: DataFrame with groups as columns
    
    Returns:
        Series of 3-month momentum changes
    """
    x3 = x.rolling(3, min_periods=3).mean()
    return agg_change(x3, 3)


def pct_trailing(s: pd.Series, win: int = 120, minp: int = 60) -> pd.Series:
    """
    Trailing empirical percentile (default 10-year window = 120 months).
    
    Formula: 100 * (count of window values strictly < current) / (len(window) - 1)
    The current month is in the window but excluded from the denominator.
    
    Args:
        s: Series to compute percentiles for
        win: Window size in months (default 120 = 10 years)
        minp: Minimum observations required (default 60 = 5 years)
    
    Returns:
        Series of trailing percentiles (0-100)
    """
    v = s.values
    out = np.full(len(v), np.nan)
    
    for i in range(len(v)):
        w = v[max(0, i - win + 1):i + 1]
        w = w[~np.isnan(w)]
        if np.isnan(v[i]) or len(w) < minp:
            continue
        out[i] = 100 * (w < v[i]).sum() / (len(w) - 1) if len(w) > 1 else np.nan
    
    return pd.Series(out, index=s.index)


def shutdown_filter(x: pd.DataFrame, thr: float = 0.2) -> pd.DataFrame:
    """
    Filter out carriers that have shut down (collapsed below 20% of peak).
    Once a carrier is below the threshold, it stays masked (sticky).
    
    Args:
        x: DataFrame with groups as columns
        thr: Threshold ratio (default 0.2 = 20%)
    
    Returns:
        DataFrame with shut-down carriers masked as NaN
    """
    pk = x.rolling(12, min_periods=1).max().shift(1)
    dead = (x < thr * pk)
    dead = dead.cummax()  # Once dead, stays dead
    return x.mask(dead)


def expand_pct(s: pd.Series, minp: int = 18) -> pd.Series:
    """
    Expanding-window percentile (used for regional bonus index).
    
    Args:
        s: Series to compute percentiles for
        minp: Minimum observations required (default 18 months)
    
    Returns:
        Series of expanding percentiles (0-100)
    """
    out = []
    vals = []
    
    for v in s.values:
        if np.isnan(v):
            out.append(np.nan)
            continue
        vals.append(v)
        if len(vals) >= minp:
            out.append(100 * np.mean(np.array(vals[:-1]) < v))
        else:
            out.append(np.nan)
    
    return pd.Series(out, index=s.index)


def score_majors_m3(
    bts_df: pd.DataFrame,
    fred_series: pd.Series,
    fred_lead_months: int = 1,
) -> pd.DataFrame:
    """
    Compute the M3 majors gauge: fast momentum, shutdown filter.

    Weights:
    - yoy: 0.15 (BTS year-over-year)
    - mom3: 0.30 (BTS 3-month momentum)
    - fyoy: 0.15 (FRED year-over-year)
    - fmom3: 0.40 (FRED 3-month momentum)

    Each factor uses its own latest available month. The result index is the
    BTS score month. By default ``fred_lead_months=1`` so FRED signals for
    BTS month T come from FRED month T+1 (typical BTS lag vs FRED). When
    T+1 is not yet published, the latest available FRED month is used
    (``combine_first`` with same-month). Pass ``fred_lead_months=0`` for
    the legacy same-month backtest fixture.

    Args:
        bts_df: BTS P-1(a) data with UNIQUE_CARRIER, date, EMPFTE columns
        fred_series: FRED CES4348100001 series (DatetimeIndex, float values)
        fred_lead_months: months to lead FRED onto the BTS index (default 1)

    Returns:
        DataFrame with columns: score, yoy, mom3, fyoy, fmom3,
        bts_as_of, fred_as_of
    """
    # Build majors panel with shutdown filter
    X = panel(bts_df, MAJ, 'EMPFTE')
    X = shutdown_filter(X)

    # Compute BTS signals (indexed by BTS month)
    yoy = pct_trailing(agg_change(X, 12))
    mom3_sig = pct_trailing(mom3(X))

    # Compute FRED signals on the FRED calendar, then map onto BTS months
    fyoy_raw = pct_trailing(fred_series.pct_change(12))
    fred_3m_avg = fred_series.rolling(3).mean()
    fmom3_raw = pct_trailing(fred_3m_avg.pct_change(3))

    if fred_lead_months and fred_lead_months > 0:
        # FRED[T+lead] scored against BTS month T; fall back to same-month
        # when the lead month is not yet available.
        fyoy_lead = fyoy_raw.shift(-fred_lead_months)
        fmom3_lead = fmom3_raw.shift(-fred_lead_months)
        fyoy = fyoy_lead.combine_first(fyoy_raw)
        fmom3 = fmom3_lead.combine_first(fmom3_raw)
        bts_idx = pd.Series(yoy.index, index=yoy.index)
        lead_available = fyoy_lead.reindex(yoy.index).notna()
        fred_month = (bts_idx + pd.DateOffset(months=fred_lead_months)).where(
            lead_available, bts_idx
        )
    else:
        fyoy = fyoy_raw
        fmom3 = fmom3_raw
        fred_month = pd.Series(yoy.index, index=yoy.index)

    signals = pd.DataFrame({
        'yoy': yoy,
        'mom3': mom3_sig,
        'fyoy': fyoy,
        'fmom3': fmom3,
    })

    weights = {'yoy': 0.15, 'mom3': 0.30, 'fyoy': 0.15, 'fmom3': 0.40}

    score = (signals * pd.Series(weights)).sum(axis=1, min_count=4) / sum(
        weights.values()
    )

    result = signals.copy()
    result.insert(0, 'score', score)
    result['bts_as_of'] = pd.Series(yoy.index, index=yoy.index)
    result['fred_as_of'] = fred_month
    return result


def score_regionals_bonus(bonus_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute the RA regional bonus index gauge.
    
    Args:
        bonus_df: DataFrame with date index and columns for each carrier's bonus
    
    Returns:
        DataFrame with columns: score, bonus_index_k, n_carriers
    """
    # Replace zeros with NaN (no figure found)
    bonus = bonus_df.where(bonus_df > 0)
    
    # Median bonus across carriers with a figure
    idx = bonus.median(axis=1)
    cnt = bonus.notna().sum(axis=1)
    
    # Forward-fill up to 6 months
    idx_f = idx.ffill(limit=6)
    
    # Expanding percentile (minimum 18 months)
    score = expand_pct(idx_f, minp=18)
    
    result = pd.DataFrame({
        'score': score,
        'bonus_index_k': idx_f / 1000,  # Convert to thousands for display
        'n_carriers': cnt
    })
    
    return result
