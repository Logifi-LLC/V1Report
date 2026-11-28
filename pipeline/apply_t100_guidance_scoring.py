"""
Apply T-100 capacity baseline to Majors guidance scoring.

Activates the 10% guidance weight only when:
  - at least 12 YoY quarters exist in data/t100_yoy_growth.csv
  - guidance_tile is available with approved items (>=3 carriers preferred for live use)

Does NOT regenerate regionals, guidance_tile, or deliveries_tile.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
LATEST = ROOT / "site" / "public" / "data" / "latest.json"
YOY_CSV = ROOT / "data" / "t100_yoy_growth.csv"
META = ROOT / "data" / "t100_baseline_meta.json"

M3_BASELINE = 17.4
# Fallback only; prefer mean of derived midpoints from guidance_tile majors items
GUIDANCE_VALUE = 1.9167
MIN_QUARTERS = 12


def guidance_value_from_tile(tile: dict) -> tuple[float, str]:
    """Mean of numeric_pct on majors panel items; else GUIDANCE_VALUE."""
    items = [i for i in (tile.get("items") or []) if i.get("panel") != "regionals"]
    nums = [float(i["numeric_pct"]) for i in items if i.get("numeric_pct") is not None]
    if nums:
        return sum(nums) / len(nums), "mean of derived midpoints"
    agg = (tile.get("guidance_aggregate") or {}).get("value_pct")
    if agg is not None:
        return float(agg), "guidance_aggregate.value_pct"
    return float(GUIDANCE_VALUE), "fallback constant"


def load_yoy_history() -> pd.Series:
    df = pd.read_csv(YOY_CSV, comment="#")
    return df["panel_mean_yoy_pct"].dropna().astype(float)


def percentile_of(value: float, history: pd.Series) -> float:
    return 100.0 * float((history < value).sum()) / float(len(history))


def zone_for(score: float) -> str:
    if score < 20:
        return "ice-cold"
    if score < 40:
        return "cold"
    if score < 60:
        return "neutral"
    if score < 80:
        return "warm"
    return "hot"


def main() -> None:
    history = load_yoy_history()
    n = len(history)
    mean_yoy = float(history.mean())

    meta = {}
    if META.exists():
        meta = json.loads(META.read_text())

    data = json.loads(LATEST.read_text())
    tile = data.get("guidance_tile", {})
    majors_items = [i for i in (tile.get("items") or []) if i.get("panel") != "regionals"]
    approved_items = len(majors_items) if tile.get("available") else 0
    guidance_value, guidance_stat = guidance_value_from_tile(tile)
    pct = percentile_of(guidance_value, history)

    activate = n >= MIN_QUARTERS and tile.get("available") is True and approved_items >= 3

    comps = data["majors"].setdefault("components", {})
    raw = M3_BASELINE * 0.90 + pct * 0.10
    if activate:
        data["majors"]["score"] = round(raw, 1)
        data["majors"]["guidance_active"] = True
        comps["yoy_weight"] = 0.135
        comps["mom3_weight"] = 0.27
        comps["fred_yoy_weight"] = 0.135
        comps["fred_mom3_weight"] = 0.36
        comps["guidance_weight"] = 0.10
    else:
        data["majors"]["score"] = M3_BASELINE
        data["majors"]["guidance_active"] = False
        comps["yoy_weight"] = 0.15
        comps["mom3_weight"] = 0.30
        comps["fred_yoy_weight"] = 0.15
        comps["fred_mom3_weight"] = 0.40
        comps["guidance_weight"] = 0.0

    comps["guidance_percentile"] = round(pct, 1)
    data["majors"]["zone"] = zone_for(data["majors"]["score"])
    # Descriptive stats: median + non-COVID typical range (percentile still uses full history)
    hist_df = pd.read_csv(YOY_CSV, comment="#")
    hist_df = hist_df.dropna(subset=["panel_mean_yoy_pct"]).copy()
    hist_df["YEAR"] = hist_df["YEAR"].astype(int)
    median_yoy = float(hist_df["panel_mean_yoy_pct"].median())
    typical = hist_df[
        ((hist_df["YEAR"] >= 2016) & (hist_df["YEAR"] <= 2019))
        | ((hist_df["YEAR"] >= 2023) & (hist_df["YEAR"] <= 2026))
    ]["panel_mean_yoy_pct"]

    data["majors"]["capacity_baseline"] = {
        "source": "BTS T-100 Domestic Segment (U.S. Carriers)",
        "metric": "ASM = SEATS x DISTANCE",
        "source_url": meta.get(
            "source_url",
            "https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4+Pn44vr45",
        ),
        "download_date": meta.get("download_date", "unknown"),
        "quarters": n,
        "mean_yoy_pct": round(mean_yoy, 2),
        "median_yoy_pct": round(median_yoy, 2),
        "typical_range_years": "2016-2019 and 2023-2026",
        "typical_range_yoy_pct": {
            "min": round(float(typical.min()), 2),
            "max": round(float(typical.max()), 2),
            "median": round(float(typical.median()), 2),
            "n_quarters": int(len(typical)),
        },
        "mean_note": "Raw mean is COVID-skewed; prefer median and typical range for description.",
        "guidance_value_pct": round(guidance_value, 4),
        "guidance_statistic": guidance_stat,
        "guidance_percentile": round(pct, 1),
        "score_raw": round(raw, 4) if activate else M3_BASELINE,
        "score_rounded": data["majors"]["score"],
        "min_quarters_required": MIN_QUARTERS,
        "active": activate,
    }

    LATEST.write_text(json.dumps(data, indent=2) + "\n")
    print(
        f"Majors={data['majors']['score']} active={activate} "
        f"percentile={pct:.1f} quarters={n} mean_yoy={mean_yoy:.2f}"
    )


if __name__ == "__main__":
    main()
