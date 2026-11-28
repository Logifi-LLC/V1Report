"""Tests for weekly pipeline material-change detection and no-change refresh."""
import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parent.parent
sys.path.insert(0, str(REPO / "pipeline"))

from detect_changes import detect_changes  # noqa: E402
from refresh_checked_as_of import refresh_checked_as_of  # noqa: E402

LATEST_JSON = REPO / "site" / "public" / "data" / "latest.json"


@pytest.fixture
def published():
    return json.loads(LATEST_JSON.read_text())


def test_identical_readings_are_no_change(published):
    draft = copy.deepcopy(published)
    draft["generated_at"] = "2099-01-01T00:00:00"
    draft["checked_as_of"] = "2099-01-01T00:00:00"
    draft["regionals_fetched_at"] = "2099-01-01T00:00:00"
    for row in draft.get("regional_carriers") or []:
        row["fetched_at"] = "2099-01-01T00:00:00"
    report = detect_changes(published, draft)
    assert report.changed is False
    assert report.reasons == []


def test_majors_score_change_is_material(published):
    draft = copy.deepcopy(published)
    draft["majors"]["score"] = round(float(draft["majors"]["score"]) + 1.0, 1)
    report = detect_changes(published, draft)
    assert report.changed is True
    assert any("Majors score" in r for r in report.reasons)


def test_regionals_score_change_is_material(published):
    draft = copy.deepcopy(published)
    draft["regionals"]["score"] = round(float(draft["regionals"]["score"]) + 2.0, 1)
    report = detect_changes(published, draft)
    assert report.changed is True
    assert any("Regionals score" in r for r in report.reasons)


def test_new_bts_or_fred_month_is_material(published):
    draft = copy.deepcopy(published)
    draft["bts_as_of"] = "2099-01"
    report = detect_changes(published, draft)
    assert report.changed is True
    assert any("BTS month" in r for r in report.reasons)

    draft2 = copy.deepcopy(published)
    draft2["fred_as_of"] = "2099-02"
    report2 = detect_changes(published, draft2)
    assert report2.changed is True
    assert any("FRED month" in r for r in report2.reasons)


def test_hiring_pace_hire_count_change_is_material(published):
    draft = copy.deepcopy(published)
    carriers = draft["majors"]["hiring_pace"]["carriers"]
    assert carriers, "fixture must include hiring pace carriers"
    carriers[0]["ytd_hires"] = float(carriers[0]["ytd_hires"]) + 25
    report = detect_changes(published, draft)
    assert report.changed is True
    assert any("Hiring pace" in r and "YTD hires" in r for r in report.reasons)


def test_regional_bonus_minimums_class_dates_changes(published):
    draft = copy.deepcopy(published)
    carriers = draft["regional_carriers"]
    assert carriers
    target = next((c for c in carriers if c.get("bonus")), carriers[0])
    code = target["code"]

    draft_bonus = copy.deepcopy(published)
    row = next(c for c in draft_bonus["regional_carriers"] if c["code"] == code)
    row["bonus"] = (row.get("bonus") or 0) + 1000
    assert detect_changes(published, draft_bonus).changed is True
    assert any(f"Regional {code} bonus" in r for r in detect_changes(published, draft_bonus).reasons)

    draft_mins = copy.deepcopy(published)
    row = next(c for c in draft_mins["regional_carriers"] if c["code"] == code)
    row["minimums_text"] = "999 TT, ATP"
    row["minimums"] = {"total_time": 999, "certificate": "ATP"}
    assert detect_changes(published, draft_mins).changed is True
    assert any("minimums changed" in r for r in detect_changes(published, draft_mins).reasons)

    draft_classes = copy.deepcopy(published)
    row = next(c for c in draft_classes["regional_carriers"] if c["code"] == code)
    row["class_dates"] = ["2099-06-01"]
    assert detect_changes(published, draft_classes).changed is True
    assert any("class dates changed" in r for r in detect_changes(published, draft_classes).reasons)


def test_refresh_checked_as_of_preserves_scores(tmp_path, published):
    path = tmp_path / "latest.json"
    path.write_text(json.dumps(published, indent=2))
    before_score = published["majors"]["score"]
    before_bts = published["bts_as_of"]

    refreshed = refresh_checked_as_of(path)
    on_disk = json.loads(path.read_text())

    assert on_disk["majors"]["score"] == before_score
    assert on_disk["bts_as_of"] == before_bts
    assert on_disk["checked_as_of"]
    assert on_disk["generated_at"] == on_disk["checked_as_of"]
    assert on_disk["refresh_kind"] == "no_change"
    assert refreshed["checked_as_of"] == on_disk["checked_as_of"]
