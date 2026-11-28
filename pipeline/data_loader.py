"""
Data loading utilities for BTS P-1(a), FRED, and historical bonus data.
"""
import pandas as pd
from pathlib import Path
from typing import Tuple


def load_historical_bts(data_dir: Path = None) -> pd.DataFrame:
    """
    Load historical BTS P-1(a) data.
    
    Args:
        data_dir: Path to data directory (default: data/historical)
    
    Returns:
        DataFrame with columns: UNIQUE_CARRIER, YEAR, MONTH, date, EMPFTE, EMPTOTAL
    """
    if data_dir is None:
        data_dir = Path(__file__).parent.parent / 'data' / 'historical'
    
    df = pd.read_csv(data_dir / 'p1a.csv')
    
    # Create date column if not present
    if 'date' not in df.columns:
        df['date'] = pd.to_datetime(dict(year=df['YEAR'], month=df['MONTH'], day=1))
    else:
        df['date'] = pd.to_datetime(df['date'])
    
    return df


def load_historical_fred(data_dir: Path = None) -> pd.Series:
    """
    Load historical FRED CES4348100001 data.
    
    Args:
        data_dir: Path to data directory (default: data/historical)
    
    Returns:
        Series with DatetimeIndex and float values
    """
    if data_dir is None:
        data_dir = Path(__file__).parent.parent / 'data' / 'historical'
    
    df = pd.read_csv(data_dir / 'fred.csv')
    
    # Handle either 'observation_date' or 'DATE' column name
    date_col = 'observation_date' if 'observation_date' in df.columns else 'DATE'
    df[date_col] = pd.to_datetime(df[date_col])
    df = df.set_index(date_col)
    
    # Return first (and only) data column
    series = df.iloc[:, 0].astype(float)
    series.index.name = 'date'
    
    return series


def load_historical_bonuses(data_dir: Path = None) -> pd.DataFrame:
    """
    Load historical regional bonus data from Wayback snapshots.
    
    Args:
        data_dir: Path to data directory (default: data/historical)
    
    Returns:
        DataFrame with date index and columns for each carrier
    """
    if data_dir is None:
        data_dir = Path(__file__).parent.parent / 'data' / 'historical'
    
    df = pd.read_csv(data_dir / 'reg_bonus_monthly.csv', index_col=0, parse_dates=True)
    df.index.name = 'date'
    
    return df


def load_fixture_variants(data_dir: Path = None) -> pd.DataFrame:
    """
    Load backtest fixture for M3 majors variant.
    
    Args:
        data_dir: Path to data directory (default: data/historical)
    
    Returns:
        DataFrame with columns: M1_base_3sig, M2_fast_momentum, M3_fast_noSpiritAfterShutdown, etc.
    """
    if data_dir is None:
        data_dir = Path(__file__).parent.parent / 'data' / 'historical'
    
    df = pd.read_csv(data_dir / 'r2_variants_monthly.csv', index_col=0, parse_dates=True)
    df.index.name = 'date'
    
    return df


def load_fixture_regional(data_dir: Path = None) -> pd.DataFrame:
    """
    Load backtest fixture for RA regional variant.
    
    Args:
        data_dir: Path to data directory (default: data/historical)
    
    Returns:
        DataFrame with columns: bonus_index_k, n_carriers, RA_wayback_bonus, etc.
    """
    if data_dir is None:
        data_dir = Path(__file__).parent.parent / 'data' / 'historical'
    
    df = pd.read_csv(data_dir / 'r2_regional.csv', index_col=0, parse_dates=True)
    df.index.name = 'date'
    
    return df


def load_all_historical() -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """
    Load all historical data needed for scoring.
    
    Returns:
        Tuple of (bts_df, fred_series, bonus_df)
    """
    bts = load_historical_bts()
    fred = load_historical_fred()
    bonus = load_historical_bonuses()
    
    return bts, fred, bonus
