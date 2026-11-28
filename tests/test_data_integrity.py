"""
Test data integrity constraints for latest.json.
Prevents regressions where publish_data.py overwrites critical fields.
"""
import json
from pathlib import Path
import pytest

LATEST_JSON = Path(__file__).parent.parent / 'site' / 'public' / 'data' / 'latest.json'


def test_regionals_has_real_data():
    """
    Fail if regionals.score is 0 with fewer than 4 carriers.
    Real regionals data should have score > 0 and at least 4 carriers.
    """
    with open(LATEST_JSON) as f:
        data = json.load(f)
    
    regionals = data['regionals']
    score = regionals.get('score', 0)
    
    # Check if we have real carrier data
    # empfte can be a float (latest value) or list (history)
    has_regional_carriers = len(data.get('regional_carriers', [])) >= 4
    
    if has_regional_carriers:
        # We have carrier data, so score must not be 0
        assert score > 0, f"Regionals has carrier data but score is {score}"
    else:
        # Placeholder data is OK if explicitly flagged
        # But if score is 0 and n_carriers < 4, something is wrong
        n_carriers = regionals.get('n_carriers', 0)
        if score == 0.0 and n_carriers < 4:
            pytest.fail(f"Regionals appears broken: score={score}, n_carriers={n_carriers}")


def test_guidance_tile_approved_data():
    """
    Fail if guidance_tile is missing approved summary when guidance is approved.
    When guidance is approved, the tile should have items and not be awaiting_approval.
    """
    with open(LATEST_JSON) as f:
        data = json.load(f)
    
    guidance_tile = data.get('guidance_tile', {})
    
    # If awaiting_approval=True and available=False, that's a placeholder (OK)
    if guidance_tile.get('awaiting_approval') and not guidance_tile.get('available'):
        return  # Placeholder is acceptable
    
    # If available=True, must have approved data
    if guidance_tile.get('available'):
        assert 'items' in guidance_tile, "guidance_tile.available but no items"
        assert len(guidance_tile.get('items', [])) > 0, "guidance_tile.items is empty"
        assert 'summary' in guidance_tile, "guidance_tile missing summary"
        assert 'approved_by' in guidance_tile, "guidance_tile missing approved_by"


def test_deliveries_tile_not_placeholder_when_data_exists():
    """
    Fail if deliveries_tile is placeholder when Boeing data exists.
    If we have Boeing delivery data, the tile should not be a placeholder.
    """
    with open(LATEST_JSON) as f:
        data = json.load(f)
    
    deliveries_tile = data.get('deliveries_tile', {})
    
    # If placeholder=True, check if we actually have data
    if deliveries_tile.get('placeholder'):
        # This is OK if no data source available
        assert not deliveries_tile.get('available'), \
            "deliveries_tile marked as placeholder but available=True"
    
    # If available=True, must not be placeholder
    if deliveries_tile.get('available'):
        assert not deliveries_tile.get('placeholder'), \
            "deliveries_tile.available but marked as placeholder"
        # Should have actual delivery data
        assert 'latest_quarter_deliveries' in deliveries_tile or 'oem' in deliveries_tile or 'items' in deliveries_tile, \
            "deliveries_tile.available but no data"


def test_majors_score_valid():
    """Majors score should be in valid range."""
    with open(LATEST_JSON) as f:
        data = json.load(f)
    
    majors_score = data['majors']['score']
    assert 0 <= majors_score <= 100, f"Majors score {majors_score} out of range [0, 100]"


def test_guidance_active_consistency():
    """
    Capacity guidance is informational only and must not be blended into Majors.
    """
    with open(LATEST_JSON) as f:
        data = json.load(f)
    
    guidance_active = data['majors'].get('guidance_active', False)
    guidance_weight = data['majors']['components'].get('guidance_weight', 0)
    
    assert guidance_active is False, 'guidance must not be active in Majors score'
    assert guidance_weight in (0, 0.0, None)
    baseline = data['majors'].get('capacity_baseline') or {}
    if baseline:
        assert baseline.get('scored_in_majors') is False
        assert baseline.get('score_raw') == data['majors']['score']
        assert baseline.get('score_rounded') == data['majors']['score']


def test_majors_has_employment_and_hiring_subreadings():
    with open(LATEST_JSON) as f:
        data = json.load(f)
    majors = data['majors']
    assert 'employment_trend' in majors
    assert 'hiring_pace' in majors
    et = majors['employment_trend']['score']
    hp = majors['hiring_pace']['score']
    assert abs(majors['score'] - (et + hp) / 2.0) < 0.15
    assert majors['hiring_pace'].get('as_of')
    assert majors['components'].get('employment_trend_weight') == 0.5
    assert majors['components'].get('hiring_pace_weight') == 0.5
    blob = json.dumps(data).lower()
    assert 'derek farmer' not in blob
    assert 'flies for republic' not in blob


def test_regionals_sec_guidance_guard():
    """
    Publicly traded regionals (SKYW, RJET) on the guidance tile must use the
    same SEC guard as majors: EDGAR URL + http_status 200. No skywest.com.
    No employer disclosure fields. Informational only; regionals score
    components must not gain a guidance weight.
    """
    with open(LATEST_JSON) as f:
        data = json.load(f)

    tile = data.get('guidance_tile') or {}
    items = tile.get('items') or []
    regionals = [i for i in items if i.get('panel') == 'regionals']

    assert len(regionals) >= 2, "Expected SKYW and RJET on guidance_tile"
    tickers = {i.get('ticker') for i in regionals}
    assert 'SKYW' in tickers and 'RJET' in tickers

    for item in regionals:
        url = item.get('source_url') or ''
        assert 'sec.gov/Archives/edgar' in url, f"{item.get('ticker')}: not EDGAR URL"
        assert 'skywest.com' not in url.lower(), "skywest.com must stay excluded"
        assert item.get('http_status') == 200, f"{item.get('ticker')}: http_status != 200"
        assert item.get('guidance'), f"{item.get('ticker')}: missing guidance"
        assert 'disclosure' not in item, f"{item.get('ticker')}: disclosure must not appear"
        # No inventing: if no verbatim, must be the explicit no-guidance string
        if not item.get('verbatim_quote'):
            assert item['guidance'] == 'no guidance in latest filing', \
                f"{item.get('ticker')}: inferred guidance without quote"

    # Regionals score must not silently pick up a guidance component
    reg = data.get('regionals') or {}
    comps = reg.get('components') or {}
    assert comps.get('guidance_weight', 0) in (0, 0.0, None) or 'guidance_weight' not in comps
    assert tile.get('regionals_informational') is True


def test_majors_guidance_is_forward_looking():
    """Majors guidance items must be Q4 outlooks with verbatim + numeric_rule."""
    with open(LATEST_JSON) as f:
        data = json.load(f)
    tile = data.get('guidance_tile') or {}
    majors = [i for i in (tile.get('items') or []) if i.get('panel') != 'regionals']
    assert len(majors) >= 3
    for item in majors:
        assert 'Q4' in (item.get('quarter') or ''), item
        assert item.get('verbatim_quote'), f"{item.get('airline')}: missing verbatim"
        ql = item['verbatim_quote'].lower()
        # Reject completed-quarter-only "on flat capacity" without forward frame
        if 'on flat capacity' in ql:
            assert 'expect' in ql or 'outlook' in ql or 'growing' in ql
        assert item.get('numeric_pct') is not None
        assert item.get('numeric_rule')
        assert 'sec.gov/Archives/edgar' in (item.get('source_url') or '')
    agg = tile.get('guidance_aggregate') or {}
    assert agg.get('statistic') == 'mean of derived midpoints'
    mean = sum(float(i['numeric_pct']) for i in majors) / len(majors)
    assert abs(float(agg['value_pct']) - mean) < 1e-3
    blob = json.dumps(tile).lower()
    assert 'derek.farmer@' not in blob


def test_blocked_carriers_have_unavailable_status():
    with open(LATEST_JSON) as f:
        data = json.load(f)
    blocked = [c for c in data.get('regional_carriers') or [] if c.get('confidence') == 'blocked']
    assert blocked, "Expected Envoy/PSA blocked entries"
    for c in blocked:
        assert c.get('status_display') or c.get('status_note'), c.get('name')


def test_mesa_not_using_bridge_air_pay():
    with open(LATEST_JSON) as f:
        data = json.load(f)
    mesa = next(c for c in data['regional_carriers'] if c['name'] == 'Mesa Airlines')
    fo = (mesa.get('pay_rates') or {}).get('first_officer')
    assert fo != 75.0
    assert 'ATP' not in (mesa.get('minimums_text') or '')


def test_fred_factors_use_latest_month():
    """FRED components are scored on fred_as_of, not forced to BTS month."""
    with open(LATEST_JSON) as f:
        data = json.load(f)
    comps = (data.get('majors') or {}).get('components') or {}
    assert comps.get('bts_scored_as_of') == data.get('bts_as_of')
    assert comps.get('fred_scored_as_of') == data.get('fred_as_of')
    # Current vintage: FRED leads BTS
    assert data['fred_as_of'] >= data['bts_as_of']
    assert comps['fred_scored_as_of'] >= comps['bts_scored_as_of']
    hist = data.get('history_12m') or []
    assert hist, 'expected history_12m'
    last = hist[-1]
    if last.get('fred_as_of') and last.get('bts_as_of'):
        assert last['fred_as_of'] >= last['bts_as_of']


if __name__ == '__main__':
    test_regionals_has_real_data()
    print("PASS: Regionals data integrity")
    
    test_guidance_tile_approved_data()
    print("PASS: Guidance tile integrity")
    
    test_deliveries_tile_not_placeholder_when_data_exists()
    print("PASS: Deliveries tile integrity")
    
    test_majors_score_valid()
    print("PASS: Majors score valid")
    
    test_guidance_active_consistency()
    print("PASS: Guidance active consistency")

    test_majors_has_employment_and_hiring_subreadings()
    print("PASS: Majors sub-readings")

    test_regionals_sec_guidance_guard()
    print("PASS: Regionals SEC guidance guard")

    test_majors_guidance_is_forward_looking()
    print("PASS: Majors forward guidance")

    test_blocked_carriers_have_unavailable_status()
    print("PASS: Blocked carriers status")

    test_mesa_not_using_bridge_air_pay()
    print("PASS: Mesa Bridge Air cleanup")

    test_fred_factors_use_latest_month()
    print("PASS: FRED latest-month alignment")
    
    print("\nAll data integrity tests passed")
