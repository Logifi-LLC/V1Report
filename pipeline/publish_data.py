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

from scoring_core import score_majors, MAJ, REG
from hiring_pace import score_hiring_pace
from data_loader import load_historical_bts, load_historical_fred, load_historical_bonuses
from scoring_regionals_unified import score_regionals_unified
from build_history import (
    apply_headline_scores,
    build_full_history,
    history_for_chart,
    write_history_csv,
)

# Optional import for extractions
try:
    from extract_regionals import consolidate_carrier_results, ExtractionResult
except ImportError:
    ExtractionResult = None
    consolidate_carrier_results = None


def bonus_data_from_regional_carriers(carriers: list) -> list:
    """
    Map published regional_carriers rows into score_regionals_unified bonus_data.

    Preserves FO / cadet classification from bonus_type when present.
    Carriers with no posted FO/cadet bonus contribute nothing to the median.
    """
    bonus_data = []
    for row in carriers or []:
        bonus_type = row.get('bonus_type')
        bonus_val = row.get('bonus')
        fo = row.get('fo_sign_on_bonus')
        cadet = row.get('cadet_bonus')
        bt = (bonus_type or '').lower()
        if fo is None and bonus_val is not None and ('fo' in bt or 'sign' in bt):
            fo = bonus_val
        if cadet is None and bonus_val is not None and 'cadet' in bt:
            cadet = bonus_val
        bonus_data.append({
            'carrier': row.get('name') or row.get('carrier'),
            'code': row.get('code'),
            'bonus': bonus_val,
            'bonus_type': bonus_type,
            'fo_sign_on_bonus': fo,
            'cadet_bonus': cadet,
        })
    return bonus_data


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
    
    # Score Part B (hiring pace) then Majors blend
    hiring_pace = score_hiring_pace()
    if hiring_pace.get('score') is None:
        raise RuntimeError(
            'Hiring pace score unavailable; check data/majors_hiring_pace.json'
        )

    from hiring_pace import hiring_pace_series_for_history
    from scoring_core import score_majors_employment_trend
    part_a_index = score_majors_employment_trend(bts_df, fred_series).index
    part_b_series = hiring_pace_series_for_history(part_a_index, live_pace=hiring_pace)

    majors_result = score_majors(
        bts_df, fred_series, hiring_pace_by_date=part_b_series
    )
    majors_latest = majors_result.dropna(subset=['score']).iloc[-1]
    majors_date = majors_latest.name
    
    # Helper to determine zone
    def get_zone(score: float) -> str:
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
    
    # Build majors data (50% employment trend + 50% hiring pace; guidance not scored)
    majors_score = round(float(majors_latest['score']), 1)
    bts_month = majors_date.strftime('%Y-%m')
    fred_month = majors_latest['fred_as_of']
    if hasattr(fred_month, 'strftime'):
        fred_month_str = fred_month.strftime('%Y-%m')
    else:
        fred_month_str = str(fred_month)[:7]
    fred_series_latest = fred_series.index[-1].strftime('%Y-%m')
    employment_trend = round(float(majors_latest['employment_trend']), 1)
    hiring_pace_score = round(float(majors_latest['hiring_pace']), 1)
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
            'guidance_percentile': None,
            'bts_scored_as_of': bts_month,
            'fred_scored_as_of': fred_month_str,
            'fred_series_latest': fred_series_latest,
            'hiring_pace_as_of': hiring_pace.get('as_of'),
            'employment_trend_as_of': bts_month,
            'fred_align_note': (
                'Employment trend: BTS YoY and FRED YoY each scored against a '
                f'fixed 1990-2019 reference. BTS month {bts_month}; FRED month '
                f'{fred_month_str} (BTS+1 when published).'
            ),
        },
        'employment_trend': {
            'score': employment_trend,
            'as_of': bts_month,
            'bts_as_of': bts_month,
            'fred_as_of': fred_month_str,
            'bts_yoy_pctile': round(float(majors_latest['bts_yoy_pctile']), 1),
            'fred_yoy_pctile': round(float(majors_latest['fred_yoy_pctile']), 1),
        },
        'hiring_pace': {
            'score': hiring_pace_score,
            'as_of': hiring_pace.get('as_of'),
            'annualized_hires': hiring_pace.get('annualized_hires'),
            'year': hiring_pace.get('year'),
            'carriers': hiring_pace.get('carriers'),
            'flags': hiring_pace.get('flags') or [],
            'status': hiring_pace.get('status'),
        },
        'guidance_active': False,
    }

    # Preserve informational T-100 capacity baseline metadata when present
    # (guidance is NOT blended into the Majors score).
    yoy_path = Path(__file__).parent.parent / 'data' / 't100_yoy_growth.csv'
    meta_path = Path(__file__).parent.parent / 'data' / 't100_baseline_meta.json'
    if yoy_path.exists():
        try:
            import pandas as pd
            hist = pd.read_csv(yoy_path, comment='#')['panel_mean_yoy_pct'].dropna().astype(float)
            if len(hist) >= 12:
                guidance_value = 1.9167
                try:
                    existing_tile = json.loads(output_path.read_text()).get('guidance_tile') or {}
                    nums = [
                        float(i['numeric_pct'])
                        for i in (existing_tile.get('items') or [])
                        if i.get('panel') != 'regionals' and i.get('numeric_pct') is not None
                    ]
                    if nums:
                        guidance_value = sum(nums) / len(nums)
                    elif (existing_tile.get('guidance_aggregate') or {}).get('value_pct') is not None:
                        guidance_value = float(existing_tile['guidance_aggregate']['value_pct'])
                except Exception:
                    pass
                pct = 100.0 * float((hist < guidance_value).sum()) / float(len(hist))
                majors_data['components']['guidance_percentile'] = round(pct, 1)
                meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
                typical = meta.get('typical_range_yoy_pct') or {}
                majors_data['capacity_baseline'] = {
                    'source': 'BTS T-100 Domestic Segment (U.S. Carriers)',
                    'metric': 'ASM = SEATS x DISTANCE',
                    'source_url': meta.get(
                        'source_url',
                        'https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4+Pn44vr45',
                    ),
                    'download_date': meta.get('download_date', 'unknown'),
                    'quarters': int(len(hist)),
                    'mean_yoy_pct': round(float(hist.mean()), 2),
                    'median_yoy_pct': round(
                        float(meta.get('panel_median_yoy_pct', hist.median())), 2
                    ),
                    'typical_range_years': meta.get(
                        'typical_range_years', '2016-2019 and 2023-2026'
                    ),
                    'typical_range_yoy_pct': {
                        'min': round(float(typical.get('min', 0)), 2),
                        'max': round(float(typical.get('max', 0)), 2),
                        'median': round(float(typical.get('median', 0)), 2),
                        'n_quarters': int(typical.get('n_quarters', 0)),
                    },
                    'mean_note': meta.get(
                        'mean_note',
                        'Raw mean is COVID-skewed; prefer median and typical range for description.',
                    ),
                    'guidance_value_pct': guidance_value,
                    'guidance_percentile': round(pct, 1),
                    'min_quarters_required': 12,
                    'active': True,
                    'scored_in_majors': False,
                    'score_raw': majors_score,
                    'score_rounded': majors_score,
                    'rounding_note': (
                        'Informational only. Majors score is 50% employment trend '
                        '+ 50% hiring pace; capacity guidance is not blended.'
                    ),
                }
        except Exception as e:
            print(f"  Warning: T-100 capacity baseline metadata not attached: {e}")
    
    # Build regional carriers list from extractions when provided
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

    # Full history (Majors M3 + Regionals BTS base); null regionals stay null.
    # Newest row is aligned to headline scores after final_regionals is known.
    full_history = build_full_history(bts_df, fred_series)

    # Load existing data to preserve deliveries/guidance tiles and the
    # regional carrier table. Regionals SCORE is always recomputed below.
    existing_deliveries = None
    existing_guidance = None
    existing_regional_carriers = None
    existing_sources = None
    existing_regionals_fetched_at = None

    if output_path.exists():
        try:
            existing = json.loads(output_path.read_text())
            existing_deliveries = existing.get('deliveries_tile')
            existing_guidance = existing.get('guidance_tile')
            existing_sources = existing.get('sources')
            existing_regionals_fetched_at = existing.get('regionals_fetched_at')
            if existing.get('regional_carriers'):
                existing_regional_carriers = existing.get('regional_carriers')
        except Exception:
            pass

    # Keep the published regional carrier table (bonuses/minimums) intact unless
    # this run supplied fresh extractions.
    final_regional_carriers = (
        regional_carriers if regional_carriers else (existing_regional_carriers or [])
    )

    # Recompute Regionals from latest BTS month + current bonus boost.
    # Never preserve a stale regionals.score from a prior publish.
    bonus_data = bonus_data_from_regional_carriers(final_regional_carriers)
    if not bonus_data:
        live_path = (
            Path(__file__).parent.parent / 'data' / 'snapshots' / 'live_regionals_latest.json'
        )
        if live_path.exists():
            from scoring_regionals_v3 import load_live_regionals_json
            bonus_data = load_live_regionals_json(live_path)

    regionals_result = score_regionals_unified(bts_df, bonus_data)
    regionals_score = regionals_result.get('score')
    if regionals_score is None or (
        isinstance(regionals_score, float) and regionals_score != regionals_score
    ):
        raise RuntimeError('Regionals score unavailable after BTS + bonus recompute')

    final_regionals = {
        'score': round(float(regionals_score), 1),
        'zone': get_zone(float(regionals_score)),
        'base_score': round(float(regionals_result['base_score']), 1),
        'bonus_boost': round(float(regionals_result['bonus_boost']), 1),
        'yoy': regionals_result.get('yoy'),
        'mom3': regionals_result.get('mom3'),
        'yoy_pct': regionals_result.get('yoy_pct'),
        'mom3_pct': regionals_result.get('mom3_pct'),
        'yoy_weight': regionals_result.get('yoy_weight', 0.3),
        'mom3_weight': regionals_result.get('mom3_weight', 0.7),
        'bonus_index_k': regionals_result.get('bonus_index_k'),
        'n_carriers_with_bonus': regionals_result.get('n_carriers_with_bonus', 0),
        'empfte': regionals_result.get('empfte'),
    }
    bts_regionals_month = bts_df['date'].max()
    regionals_as_of = (
        bts_regionals_month.strftime('%Y-%m')
        if hasattr(bts_regionals_month, 'strftime')
        else str(bts_regionals_month)[:7]
    )
    final_regionals_fetched_at = (
        existing_regionals_fetched_at
        if existing_regionals_fetched_at
        else datetime.now().isoformat()
    )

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
            'as_of': regionals_as_of,
            'frequency': 'Weekly'
        }
    ]

    # Prefer existing sources notes (e.g. 7-carrier regional note) when present
    final_sources = existing_sources if existing_sources else sources
    # Keep BTS/FRED as_of current even when preserving source notes
    for src in final_sources:
        name = (src.get('name') or '')
        if 'P-1(a)' in name:
            src['as_of'] = majors_date.strftime('%Y-%m')
        elif 'FRED' in name or 'CES4348100001' in name:
            src['as_of'] = fred_series.index[-1].strftime('%Y-%m')

    # Align newest history month to published headline (bonus overlay)
    full_history = apply_headline_scores(
        full_history,
        majors_data['score'],
        final_regionals.get('score'),
    )
    history_chart = history_for_chart(full_history)
    history_12m = history_chart[-12:] if len(history_chart) >= 12 else history_chart
    
    now_stamp = datetime.now().isoformat()
    data = {
        'generated_at': now_stamp,
        'checked_as_of': now_stamp,
        'bts_as_of': majors_date.strftime('%Y-%m'),
        'fred_as_of': fred_series.index[-1].strftime('%Y-%m'),
        'regionals_fetched_at': final_regionals_fetched_at,
        'majors': majors_data,
        'regionals': final_regionals,
        'regional_carriers': final_regional_carriers,
        'history': full_history,
        'history_12m': history_12m,
        'sources': final_sources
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
    csv_path = output_path.parent / 'history.csv'
    write_history_csv(full_history, csv_path)
    
    print(f"Published to {output_path}")
    print(f"  Majors: {majors_data['score']} ({majors_data['zone']})")
    print(
        f"  Regionals: {final_regionals['score']} ({final_regionals['zone']}) "
        f"[recomputed base {final_regionals['base_score']} + "
        f"bonus {final_regionals['bonus_boost']}]"
    )
    print(f"  Guidance tile: {'preserved' if existing_guidance else 'placeholder'}")
    print(f"  Deliveries tile: {'preserved' if existing_deliveries else 'placeholder'}")
    print(f"  History: {len(full_history)} months (12m slice: {len(history_12m)})")
    print(f"  CSV: {csv_path}")
    
    return output_path


if __name__ == '__main__':
    # Load historical data (must already include merged snapshots)
    print("Loading historical data...")
    bts = load_historical_bts()
    fred = load_historical_fred()
    bonus = load_historical_bonuses()
    
    print(f"BTS: {len(bts)} rows, through {bts['date'].max().strftime('%Y-%m')}")
    print(f"FRED: {len(fred)} months, through {fred.index[-1].strftime('%Y-%m')}")
    print(f"Bonus history: {bonus.shape}, through {bonus.index[-1].strftime('%Y-%m')}")
    
    # Generate latest.json
    output = generate_latest_json(bts, fred, bonus)
    
    print(f"\nPublished to {output}")
