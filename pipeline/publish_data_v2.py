"""
Publish data v2: Uses live regional data, handles insufficient data, includes tiles.
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import sys

sys.path.insert(0, str(Path(__file__).parent))

from scoring_core import score_majors_m3
from data_loader import load_historical_bts, load_historical_fred
from scoring_regionals_v2 import score_regionals_v2, load_live_regionals_json


def get_zone(score: Optional[float]) -> str:
    """Get zone from score."""
    if score is None:
        return 'unknown'
    if score < 20:
        return 'ice-cold'
    elif score < 40:
        return 'cold'
    elif score < 60:
        return 'neutral'
    elif score < 80:
        return 'warm'
    else:
        return 'hot'


def generate_latest_json_v2(
    bts_df,
    fred_series,
    live_regionals_path: Path,
    output_path: Optional[Path] = None
) -> Path:
    """
    Generate latest.json with live regional data.
    
    Args:
        bts_df: BTS P-1(a) DataFrame
        fred_series: FRED CES4348100001 Series
        live_regionals_path: Path to live regionals JSON
        output_path: Where to save (default: site/public/data/latest.json)
    
    Returns:
        Path to the generated file
    """
    if output_path is None:
        output_path = Path(__file__).parent.parent / 'site' / 'public' / 'data' / 'latest.json'
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Score majors
    majors_result = score_majors_m3(bts_df, fred_series)
    majors_latest = majors_result.dropna(subset=['score']).iloc[-1]
    majors_date = majors_latest.name
    
    # Load live regionals
    bonus_data, minimums_data = load_live_regionals_json(live_regionals_path)
    
    # Score regionals v2 (with minimums)
    from data_loader import load_historical_bonuses
    historical = load_historical_bonuses()
    historical_median = historical.median(axis=1)
    
    regionals_result = score_regionals_v2(bonus_data, minimums_data, historical_median)
    
    # Build majors data
    majors_data = {
        'score': round(majors_latest['score'], 1),
        'zone': get_zone(majors_latest['score']),
        'components': {
            'yoy': round(majors_latest['yoy'], 1),
            'mom3': round(majors_latest['mom3'], 1),
            'fyoy': round(majors_latest['fyoy'], 1),
            'fmom3': round(majors_latest['fmom3'], 1)
        }
    }
    
    # Build regionals data
    regionals_data = {
        'score': regionals_result.get('score'),
        'zone': get_zone(regionals_result.get('score')),
        'insufficient_data': regionals_result.get('insufficient_data', False),
        'n_carriers_with_bonus': regionals_result.get('n_carriers_with_bonus', 0),
        'n_carriers_total': regionals_result.get('n_carriers_total', 0),
        'bonus_index_k': regionals_result.get('bonus_index_k'),
        'bonus_score': regionals_result.get('bonus_score'),
        'minimums_score': regionals_result.get('minimums_score'),
        'bonus_weight': regionals_result.get('bonus_weight', 0.85),
        'minimums_weight': regionals_result.get('minimums_weight', 0.15)
    }
    
    if regionals_result.get('insufficient_data'):
        regionals_data['reason'] = regionals_result.get('reason', '')
    
    # Build regional carriers list from live data
    live_data = json.loads(live_regionals_path.read_text())
    regional_carriers = []
    
    for carrier_key, carrier in live_data.get('carriers', {}).items():
        if not carrier.get('fetch_success'):
            carrier_data = {
                'name': carrier['carrier'],
                'code': carrier['code'],
                'fetch_error': carrier.get('fetch_error', 'Unknown error'),
                'fetched_at': carrier['fetched_at']
            }
        else:
            # Get primary bonus (FO or cadet, not DEC)
            primary_bonus = carrier.get('fo_sign_on_bonus') or carrier.get('cadet_bonus') or carrier.get('bonus')
            bonus_type = None
            if carrier.get('fo_sign_on_bonus'):
                bonus_type = 'FO Sign-on'
            elif carrier.get('cadet_bonus'):
                bonus_type = 'Cadet'
            
            carrier_data = {
                'name': carrier['carrier'],
                'code': carrier['code'],
                'bonus': primary_bonus,
                'bonus_type': bonus_type,
                'dec_captain_bonus': carrier.get('dec_captain_bonus'),
                'bonus_context': carrier.get('bonus_context', ''),
                'minimums': carrier.get('minimums', {}),
                'minimums_text': carrier.get('minimums_text', ''),
                'class_dates': carrier.get('class_dates', []),
                'pay_rates': carrier.get('pay_rates', {}),
                'url': carrier['url'],
                'fetched_at': carrier['fetched_at'],
                'confidence': carrier.get('confidence', 'low'),
                'excerpts': carrier.get('excerpts', [])
            }
        regional_carriers.append(carrier_data)
    
    # Generate 12-month history
    history_12m = []
    majors_history = majors_result['score'].dropna().tail(12)
    
    for date in majors_history.index[-12:]:
        m_score = majors_history.get(date, None)
        
        if m_score is not None:
            history_12m.append({
                'date': date.strftime('%Y-%m-%d'),
                'majors': round(m_score, 1),
                'regionals': None  # Historical regionals not meaningful with insufficient live data
            })
    
    # Build sources list
    sources = [
        {
            'name': 'BTS Schedule P-1(a)',
            'description': 'Monthly carrier employment (EMPFTE, all occupations)',
            'url': 'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF',
            'as_of': majors_date.strftime('%Y-%m'),
            'frequency': 'Monthly',
            'notes': 'All employees (not pilots only), ~6-week lag'
        },
        {
            'name': 'FRED CES4348100001',
            'description': 'All Employees, Air Transportation (thousands, seasonally adjusted)',
            'url': 'https://fred.stlouisfed.org/series/CES4348100001',
            'as_of': fred_series.index[-1].strftime('%Y-%m'),
            'frequency': 'Monthly',
            'notes': 'Industry-wide air transportation, ~1-month lag'
        },
        {
            'name': 'Regional Airline Recruiting Pages',
            'description': 'Live-fetched bonuses, minimums, and class dates',
            'url': '',
            'as_of': live_data.get('generated_at', datetime.now().isoformat()),
            'frequency': 'Monthly',
            'notes': '6 carriers tracked (Endeavor, Envoy, Piedmont, Mesa, PSA, Republic). SkyWest excluded (ToS). FAPA not yet granted.'
        }
    ]
    
    # Deliveries tile (placeholder - no free reliable source)
    deliveries_tile = {
        'available': False,
        'placeholder': True,
        'reason': 'No reliable free public data source for narrow-body deliveries. Boeing and Airbus publish annual/quarterly summaries but not monthly machine-level delivery schedules. FlightGlobal and Cirium have this data but are subscription-only.'
    }
    
    # Guidance tile - sample data for Derek's approval
    from fetch_guidance import get_sample_guidance, generate_guidance_summary
    guidance_items = get_sample_guidance()
    
    guidance_tile = {
        'available': True,
        'items': guidance_items,
        'summary': generate_guidance_summary(guidance_items)
    }
    
    # Build complete data structure
    data = {
        'generated_at': datetime.now().isoformat(),
        'bts_as_of': majors_date.strftime('%Y-%m'),
        'fred_as_of': fred_series.index[-1].strftime('%Y-%m'),
        'regionals_fetched_at': live_data.get('generated_at', datetime.now().isoformat()),
        'majors': majors_data,
        'regionals': regionals_data,
        'regional_carriers': regional_carriers,
        'history_12m': history_12m,
        'sources': sources,
        'deliveries_tile': deliveries_tile,
        'guidance_tile': guidance_tile
    }
    
    # Write to file
    output_path.write_text(json.dumps(data, indent=2))
    
    print(f"Published to {output_path}")
    print(f"  Majors: {majors_data['score']} ({majors_data['zone']})")
    if regionals_data['insufficient_data']:
        print(f"  Regionals: INSUFFICIENT DATA - {regionals_data['reason']}")
    else:
        print(f"  Regionals: {regionals_data['score']} ({regionals_data['zone']})")
    print(f"  History: {len(history_12m)} months")
    print(f"  Regional carriers fetched: {len(regional_carriers)}")
    
    return output_path


if __name__ == '__main__':
    # Load historical data
    print("Loading historical data...")
    bts = load_historical_bts()
    fred = load_historical_fred()
    
    print(f"BTS: {len(bts)} rows, through {bts['date'].max().strftime('%Y-%m')}")
    print(f"FRED: {len(fred)} months, through {fred.index[-1].strftime('%Y-%m')}")
    
    # Check for live regionals
    live_path = Path(__file__).parent.parent / 'data' / 'snapshots' / 'live_regionals_20261127.json'
    if not live_path.exists():
        print(f"\nERROR: Live regionals data not found at {live_path}")
        print("Run: python3 pipeline/fetch_live_regionals.py")
        sys.exit(1)
    
    print(f"Live regionals: {live_path}")
    
    # Generate latest.json
    output = generate_latest_json_v2(bts, fred, live_path)
    
    print(f"\n✓ Published to {output}")
