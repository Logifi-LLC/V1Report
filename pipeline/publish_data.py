"""
Publish scored data to JSON for the static site.
Generates public/data/latest.json and history files.
"""
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import sys

# Add pipeline to path
pipeline_dir = Path(__file__).parent
if str(pipeline_dir) not in sys.path:
    sys.path.insert(0, str(pipeline_dir))

from scoring_core import score_majors_m3, score_regionals_bonus, MAJ, REG
from data_loader import load_historical_bts, load_historical_fred, load_historical_bonuses

# Optional import for extractions
try:
    from extract_regionals import consolidate_carrier_results, ExtractionResult
except ImportError:
    ExtractionResult = None
    consolidate_carrier_results = None


def generate_latest_json(
    bts_df,
    fred_series,
    bonus_df,
    regional_extractions: Optional[Dict[str, ExtractionResult]] = None,
    output_path: Optional[Path] = None
) -> Path:
    """
    Generate the latest.json file for the site.
    
    Args:
        bts_df: BTS P-1(a) DataFrame
        fred_series: FRED CES4348100001 Series
        bonus_df: Regional bonus DataFrame
        regional_extractions: Optional dict of carrier extractions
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
    
    # Score regionals
    regionals_result = score_regionals_bonus(bonus_df)
    regionals_latest = regionals_result.dropna(subset=['bonus_index_k']).iloc[-1]
    regionals_date = regionals_latest.name
    
    # Helper to determine zone
    def get_zone(score: float) -> str:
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
    regionals_score = regionals_latest.get('score', 0.0)
    if regionals_score is None or (isinstance(regionals_score, float) and regionals_score != regionals_score):  # NaN check
        regionals_score = 0.0
    
    regionals_data = {
        'score': round(regionals_score, 1),
        'zone': get_zone(regionals_score),
        'bonus_index_k': round(regionals_latest['bonus_index_k'], 1),
        'n_carriers': int(regionals_latest['n_carriers'])
    }
    
    # Build regional carriers list
    regional_carriers = []
    if regional_extractions:
        for carrier_key, extraction in regional_extractions.items():
            carrier_data = {
                'name': extraction.carrier,
                'code': carrier_key.upper(),
                'bonus': extraction.bonus,
                'bonus_context': extraction.bonus_context,
                'minimums_text': extraction.minimums_text,
                'pay_rates': extraction.pay_rates,
                'url': f"https://careers.{carrier_key}.com/",  # Placeholder
                'fetched_at': datetime.now().isoformat(),
                'confidence': extraction.confidence
            }
            regional_carriers.append(carrier_data)
    
    # Generate 12-month history
    history_12m = []
    
    # Get last 12 months of data
    majors_history = majors_result['score'].dropna().tail(12)
    regionals_history = regionals_result['score'].tail(12)
    
    # Align dates
    for date in majors_history.index[-12:]:
        m_score = majors_history.get(date, None)
        r_score = regionals_history.get(date, 0.0)
        
        if m_score is not None:
            history_12m.append({
                'date': date.strftime('%Y-%m-%d'),
                'majors': round(m_score, 1),
                'regionals': round(r_score, 1) if r_score == r_score else 0.0  # NaN check
            })
    
    # Build sources list
    sources = [
        {
            'name': 'BTS Schedule P-1(a)',
            'description': 'Monthly carrier employment (EMPFTE)',
            'url': 'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF',
            'as_of': majors_date.strftime('%Y-%m'),
            'frequency': 'Monthly'
        },
        {
            'name': 'FRED CES4348100001',
            'description': 'All Employees, Air Transportation',
            'url': 'https://fred.stlouisfed.org/series/CES4348100001',
            'as_of': fred_series.index[-1].strftime('%Y-%m'),
            'frequency': 'Monthly'
        },
        {
            'name': 'Regional Airline Recruiting Pages',
            'description': 'Posted hiring bonuses and minimums',
            'url': '',
            'as_of': regionals_date.strftime('%Y-%m'),
            'frequency': 'Monthly'
        }
    ]
    
    # Build complete data structure
    # Load existing data to preserve deliveries_tile, guidance_tile, and regionals if present
    existing_deliveries = None
    existing_guidance = None
    existing_regionals = None
    existing_regional_carriers = None
    
    if output_path.exists():
        try:
            existing = json.loads(output_path.read_text())
            existing_deliveries = existing.get('deliveries_tile')
            existing_guidance = existing.get('guidance_tile')
            # Preserve regionals if it has real data (score > 0 and carriers)
            if existing.get('regionals', {}).get('score', 0) > 0:
                existing_regionals = existing.get('regionals')
                existing_regional_carriers = existing.get('regional_carriers')
        except:
            pass
    
    # Use existing regionals if available, otherwise use newly computed
    final_regionals = existing_regionals if existing_regionals else regionals_data
    final_regional_carriers = existing_regional_carriers if existing_regional_carriers else regional_carriers
    
    data = {
        'generated_at': datetime.now().isoformat(),
        'bts_as_of': majors_date.strftime('%Y-%m'),
        'fred_as_of': fred_series.index[-1].strftime('%Y-%m'),
        'regionals_fetched_at': regionals_date.isoformat(),
        'majors': majors_data,
        'regionals': final_regionals,
        'regional_carriers': final_regional_carriers,
        'history_12m': history_12m,
        'sources': sources
    }
    
    # Preserve deliveries_tile if exists, otherwise placeholder
    if existing_deliveries:
        data['deliveries_tile'] = existing_deliveries
    else:
        data['deliveries_tile'] = {
            'available': False,
            'placeholder': True,
            'reason': 'No free source available'
        }
    
    # Preserve guidance_tile if exists, otherwise placeholder
    if existing_guidance:
        data['guidance_tile'] = existing_guidance
    else:
        data['guidance_tile'] = {
            'available': False,
            'awaiting_approval': True
        }
    
    # Write to file
    output_path.write_text(json.dumps(data, indent=2))
    
    print(f"Published to {output_path}")
    print(f"  Majors: {majors_data['score']} ({majors_data['zone']})")
    print(f"  Regionals: {final_regionals['score']} ({final_regionals['zone']}) {'[preserved]' if existing_regionals else '[computed]'}")
    print(f"  Guidance tile: {'preserved' if existing_guidance else 'placeholder'}")
    print(f"  Deliveries tile: {'preserved' if existing_deliveries else 'placeholder'}")
    print(f"  History: {len(history_12m)} months")
    
    return output_path


if __name__ == '__main__':
    # Load historical data
    print("Loading historical data...")
    bts = load_historical_bts()
    fred = load_historical_fred()
    bonus = load_historical_bonuses()
    
    print(f"BTS: {len(bts)} rows, through {bts['date'].max().strftime('%Y-%m')}")
    print(f"FRED: {len(fred)} months, through {fred.index[-1].strftime('%Y-%m')}")
    print(f"Bonus: {bonus.shape}, through {bonus.index[-1].strftime('%Y-%m')}")
    
    # Generate latest.json
    output = generate_latest_json(bts, fred, bonus)
    
    print(f"\n✓ Published to {output}")
