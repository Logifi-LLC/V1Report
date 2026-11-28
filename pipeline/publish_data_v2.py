"""
Publish data v2: Uses live regional data, handles insufficient data, includes tiles.
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import sys

sys.path.insert(0, str(Path(__file__).parent))

from scoring_core import score_majors, score_majors_employment_trend
from hiring_pace import hiring_pace_series_for_history, score_hiring_pace
from data_loader import load_historical_bts, load_historical_fred
from scoring_regionals_unified import score_regionals_unified as score_regionals_v3, score_regionals_base_unified
from scoring_regionals_v3 import load_live_regionals_json
from fetch_deliveries import get_deliveries_data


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
    
    # Score majors (50% employment trend + 50% hiring pace)
    hiring_pace = score_hiring_pace()
    part_a_index = score_majors_employment_trend(bts_df, fred_series).index
    part_b_series = hiring_pace_series_for_history(part_a_index, live_pace=hiring_pace)
    majors_result = score_majors(
        bts_df, fred_series, hiring_pace_by_date=part_b_series
    )
    majors_latest = majors_result.dropna(subset=['score']).iloc[-1]
    majors_date = majors_latest.name
    
    # Load live regionals
    bonus_data = load_live_regionals_json(live_regionals_path)
    
    # Score regionals v3 (BTS base + bonus overlay)
    regionals_result = score_regionals_v3(bts_df, bonus_data)
    
    # Build majors data
    bts_month = majors_date.strftime('%Y-%m')
    fred_month = majors_latest['fred_as_of']
    fred_month_str = (
        fred_month.strftime('%Y-%m') if hasattr(fred_month, 'strftime') else str(fred_month)[:7]
    )
    employment_trend = round(float(majors_latest['employment_trend']), 1)
    hiring_pace_score = round(float(majors_latest['hiring_pace']), 1)
    majors_score = round(float(majors_latest['score']), 1)
    majors_data = {
        'score': majors_score,
        'zone': get_zone(majors_score),
        'components': {
            'employment_trend': employment_trend,
            'hiring_pace': hiring_pace_score,
            'employment_trend_weight': 0.5,
            'hiring_pace_weight': 0.5,
            'bts_yoy_pctile': round(float(majors_latest['bts_yoy_pctile']), 1),
            'fred_yoy_pctile': round(float(majors_latest['fred_yoy_pctile']), 1),
            'guidance_weight': 0.0,
            'bts_scored_as_of': bts_month,
            'fred_scored_as_of': fred_month_str,
            'hiring_pace_as_of': hiring_pace.get('as_of'),
        },
        'employment_trend': {
            'score': employment_trend,
            'as_of': bts_month,
            'bts_as_of': bts_month,
            'fred_as_of': fred_month_str,
        },
        'hiring_pace': {
            'score': hiring_pace_score,
            'as_of': hiring_pace.get('as_of'),
            'annualized_hires': hiring_pace.get('annualized_hires'),
            'carriers': hiring_pace.get('carriers'),
            'flags': hiring_pace.get('flags') or [],
        },
        'guidance_active': False,
    }
    
    # Build regionals data (v3: BTS base + bonus overlay)
    regionals_data = {
        'score': regionals_result.get('score'),
        'zone': get_zone(regionals_result.get('score')),
        'base_score': regionals_result.get('base_score'),
        'bonus_boost': regionals_result.get('bonus_boost'),
        'yoy': regionals_result.get('yoy'),
        'mom3': regionals_result.get('mom3'),
        'yoy_pct': regionals_result.get('yoy_pct'),
        'mom3_pct': regionals_result.get('mom3_pct'),
        'yoy_weight': regionals_result.get('yoy_weight', 0.3),
        'mom3_weight': regionals_result.get('mom3_weight', 0.7),
        'bonus_index_k': regionals_result.get('bonus_index_k'),
        'n_carriers_with_bonus': regionals_result.get('n_carriers_with_bonus', 0),
        'empfte': regionals_result.get('empfte')
    }
    
    # Build regional carriers list from live data - ONLY SUCCESSFUL FETCHES
    live_data = json.loads(live_regionals_path.read_text())
    regional_carriers = []
    
    for carrier_key, carrier in live_data.get('carriers', {}).items():
        # Skip failed fetches (don't show on public site)
        if not carrier.get('fetch_success'):
            continue
        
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
    majors_history = majors_result['score'].dropna()
    
    # Generate regionals base history (without bonus, since we don't have historical bonus data)
    regionals_base_history = score_regionals_base_unified(bts_df)
    
    # Get last 12 months OR include latest month if it's beyond history
    latest_date = majors_history.index[-1]
    history_dates = majors_history.index[-12:]
    
    for date in history_dates:
        m_score = majors_history.get(date, None)
        r_score = regionals_base_history.loc[date, 'base_score'] if date in regionals_base_history.index else None
        
        if m_score is not None:
            history_12m.append({
                'date': date.strftime('%Y-%m-%d'),
                'majors': round(m_score, 1),
                'regionals': round(r_score, 1) if r_score is not None else None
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
            'notes': '7 carriers tracked (Endeavor, Envoy, Piedmont, Mesa, PSA, Republic, Air Wisconsin). SkyWest excluded (ToS). FAPA not yet granted.'
        }
    ]
    
    # Deliveries tile (Boeing 737 narrowbody data from quarterly earnings)
    deliveries_data = get_deliveries_data()
    deliveries_tile = {
        'available': True,
        'latest_quarter': deliveries_data['latest_quarter'],
        'latest_quarter_deliveries': deliveries_data['latest_quarter_deliveries'],
        'trailing_12mo': deliveries_data['trailing_12mo'],
        'yoy_change': deliveries_data['yoy_change'],
        'yoy_pct': deliveries_data['yoy_pct'],
        'as_of': deliveries_data['as_of'],
        'source_name': deliveries_data['source_name'],
        'source_url': deliveries_data['source_url'],
        'notes': deliveries_data['notes']
    }
    
    # Guidance tile - awaiting first approved update
    # Draft guidance for approval email (not shown on public site until approved)
    try:
        from draft_guidance import draft_guidance
        draft_data = draft_guidance()
        guidance_tile = {
            'available': False,
            'awaiting_approval': True,
            'message': 'Awaiting first approved update',
            'draft': draft_data  # For approval email only, not public site
        }
    except Exception as e:
        print(f"Warning: Could not generate guidance draft: {e}")
        guidance_tile = {
            'available': False,
            'awaiting_approval': True,
            'message': 'Awaiting first approved update'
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
    print(f"  Regionals: {regionals_data['score']:.1f} ({regionals_data['zone']})")
    print(f"    Base: {regionals_data['base_score']:.1f}, Bonus: +{regionals_data['bonus_boost']:.1f}")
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
