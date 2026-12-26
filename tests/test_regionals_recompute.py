"""Regionals must be recomputed from latest BTS + bonus boost, never preserved."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
PIPELINE = REPO / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

from publish_data import (  # noqa: E402
    bonus_data_from_regional_carriers,
    generate_latest_json,
)
from data_loader import (  # noqa: E402
    load_historical_bonuses,
    load_historical_bts,
    load_historical_fred,
)
from scoring_regionals_unified import (  # noqa: E402
    calculate_bonus_boost,
    score_regionals_unified,
)


# Current published regional table bonuses (keep intact in publish).
SAMPLE_CARRIERS = [
    {"name": "Endeavor Air", "code": "9E", "bonus": None, "bonus_type": None},
    {"name": "Envoy Air", "code": "MQ", "bonus": None, "bonus_type": None},
    {
        "name": "Piedmont Airlines",
        "code": "PT",
        "bonus": 4500.0,
        "bonus_type": "Cadet",
    },
    {
        "name": "Mesa Airlines",
        "code": "YV",
        "bonus": 40000.0,
        "bonus_type": "FO Sign-on",
        "dec_captain_bonus": 110000.0,
    },
    {"name": "PSA Airlines", "code": "OH", "bonus": None, "bonus_type": None},
    {"name": "Republic Airways", "code": "YX", "bonus": None, "bonus_type": None},
    {
        "name": "Air Wisconsin",
        "code": "ZW",
        "bonus": 5000.0,
        "bonus_type": "FO Sign-on",
    },
]


def test_bonus_data_maps_piedmont_mesa_airwisconsin():
    bonus_data = bonus_data_from_regional_carriers(SAMPLE_CARRIERS)
    boost = calculate_bonus_boost(bonus_data)
    # Median of 4500 / 40000 / 5000 = 5000 → 0.5 boost
    assert boost["n_carriers"] == 3
    assert boost["bonus_index_k"] == pytest.approx(5.0)
    assert boost["bonus_boost"] == pytest.approx(0.5)


def test_publish_recomputes_regionals_instead_of_preserving(tmp_path: Path):
    bts = load_historical_bts()
    fred = load_historical_fred()
    bonus = load_historical_bonuses()

    out = tmp_path / "latest.json"
    # Seed a stale regionals score that would previously have been preserved.
    stale = {
        "regionals": {
            "score": 59.0,
            "zone": "neutral",
            "base_score": 58.5,
            "bonus_boost": 0.5,
        },
        "regional_carriers": SAMPLE_CARRIERS,
        "regionals_fetched_at": "2026-11-27T22:02:31.747405",
        "deliveries_tile": {"available": False, "placeholder": True},
        "guidance_tile": {"available": False, "awaiting_approval": True},
        "sources": [],
    }
    out.write_text(json.dumps(stale))

    generate_latest_json(bts, fred, bonus, output_path=out)
    data = json.loads(out.read_text())

    expected = score_regionals_unified(
        bts, bonus_data_from_regional_carriers(SAMPLE_CARRIERS)
    )
    assert data["regionals"]["score"] == round(float(expected["score"]), 1)
    assert data["regionals"]["score"] != 59.0
    assert data["regionals"]["base_score"] == round(float(expected["base_score"]), 1)
    assert data["regionals"]["bonus_boost"] == round(float(expected["bonus_boost"]), 1)

    # Carrier table preserved (bonuses unchanged)
    by_name = {c["name"]: c for c in data["regional_carriers"]}
    assert by_name["Piedmont Airlines"]["bonus"] == 4500.0
    assert by_name["Mesa Airlines"]["bonus"] == 40000.0
    assert by_name["Mesa Airlines"]["dec_captain_bonus"] == 110000.0
    assert by_name["Air Wisconsin"]["bonus"] == 5000.0
    assert by_name["Endeavor Air"]["bonus"] is None
    assert by_name["Republic Airways"]["bonus"] is None
