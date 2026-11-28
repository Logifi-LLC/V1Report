#!/usr/bin/env python3
"""
Refresh majors guidance tile from SEC EX-99.1 forward outlooks and recompute
the 10% guidance component.

Rules:
  - Prefer forward-looking (next quarter / full year) capacity language.
  - Reject past-quarter results (e.g. 'on flat capacity' for the completed quarter).
  - Store verbatim quote + derived numeric with an explicit numeric_rule.
  - Aggregate = mean of derived midpoints (labelled in capacity_baseline).
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

USER_AGENT = "V1Report derek.farmer@logifi.io"
ROOT = Path(__file__).resolve().parent.parent
LATEST = ROOT / "site" / "public" / "data" / "latest.json"
YOY_CSV = ROOT / "data" / "t100_yoy_growth.csv"

FILINGS = [
    {
        "airline": "Delta Air Lines",
        "ticker": "DAL",
        "url": "https://www.sec.gov/Archives/edgar/data/27904/000002790426000035/deltaairlinesannouncessept.htm",
        "filing_date": "2026-10-09",
        "quote_re": r"With seats growing less than 2 percent[^.]*\.",
        "numeric_pct": 1.0,
        "numeric_rule": (
            "December-quarter outlook: seats growing 'less than 2 percent'. "
            "Scored as 1.0 (midpoint of 0–2%)."
        ),
        "guidance": "Seats growing less than 2% (December quarter outlook)",
    },
    {
        "airline": "Alaska Air Group",
        "ticker": "ALK",
        "url": "https://www.sec.gov/Archives/edgar/data/766421/000076642126000046/ex99110202026earningsrelea.htm",
        "filing_date": "2026-10-23",
        "quote_re": (
            r"Air Group expects capacity to grow approximately 1% to 1\.5% "
            r"year-over-year[^.]*\."
        ),
        "numeric_pct": 1.25,
        "numeric_rule": "Q4 outlook range 1% to 1.5%; scored midpoint 1.25%.",
        "guidance": "~1–1.5% capacity growth YoY (midpoint 1.25%)",
    },
    {
        "airline": "Southwest Airlines",
        "ticker": "LUV",
        "url": "https://www.sec.gov/Archives/edgar/data/92380/000009238026000104/er-9302026xerdoc.htm",
        "filing_date": "2026-10-22",
        "quote_re": r"4Q 2026 Forecast Adjusted EPS 1,2 \$0\.55 to \$0\.80 ASMs \(a\), year-over-year 3% to 4%",
        "numeric_pct": 3.5,
        "numeric_rule": "4Q ASM outlook range 3% to 4%; scored midpoint 3.5%.",
        "guidance": "3–4% ASM growth YoY (midpoint 3.5%)",
    },
]


def fetch_text(url: str) -> tuple[str, int]:
    time.sleep(0.12)
    resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
    if resp.status_code != 200:
        return "", resp.status_code
    text = BeautifulSoup(resp.text, "lxml").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text), 200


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


def main() -> int:
    items = []
    values = []
    for spec in FILINGS:
        text, status = fetch_text(spec["url"])
        m = re.search(spec["quote_re"], text) if text else None
        if not m:
            raise SystemExit(f"Missing forward quote for {spec['ticker']}")
        quote = m.group(0)
        # Guard: reject obvious past-quarter-only language without forward frame
        lower = quote.lower()
        if "growing less than" not in lower and "expects capacity" not in lower and "year-over-year 3%" not in lower:
            if re.search(r"\bon flat capacity\b", lower) and "expect" not in lower:
                raise SystemExit(f"Rejected past-quarter quote for {spec['ticker']}: {quote}")
        items.append(
            {
                "airline": spec["airline"],
                "ticker": spec["ticker"],
                "panel": "majors",
                "quarter": "Q4 2026 outlook",
                "guidance": spec["guidance"],
                "verbatim_quote": quote,
                "numeric_pct": spec["numeric_pct"],
                "numeric_rule": spec["numeric_rule"],
                "source_url": spec["url"],
                "http_status": status,
                "filing_date": spec["filing_date"],
            }
        )
        values.append(spec["numeric_pct"])
        print(f"{spec['ticker']}: {spec['numeric_pct']}% <- {quote[:100]}...")

    mean_v = sum(values) / len(values)
    hist = pd.read_csv(YOY_CSV, comment="#")["panel_mean_yoy_pct"].dropna().astype(float)
    pct = 100.0 * float((hist < mean_v).sum()) / float(len(hist))
    m3 = 17.4
    raw = m3 * 0.9 + pct * 0.1
    score = round(raw, 1)

    data = json.loads(LATEST.read_text())
    regionals = [
        i
        for i in (data.get("guidance_tile") or {}).get("items") or []
        if i.get("panel") == "regionals"
    ]
    tile = data.setdefault("guidance_tile", {})
    tile["available"] = True
    tile["approved_by"] = "Derek"
    tile["as_of"] = "Q4 2026 outlooks from Q3 2026 earnings (Oct 2026)"
    tile["items"] = items + regionals
    tile["guidance_aggregate"] = {
        "statistic": "mean of derived midpoints",
        "value_pct": round(mean_v, 4),
        "carriers": {i["ticker"]: i["numeric_pct"] for i in items},
    }
    tile["summary"] = (
        f"Majors Q4 2026 capacity outlooks (mean of derived midpoints {mean_v:.2f}% YoY): "
        f"Delta seats <2% (scored 1.0%), Alaska 1–1.5% (midpoint 1.25%), "
        f"Southwest 3–4% (midpoint 3.5%). Quotes are verbatim from SEC EX-99.1; "
        f"scored numbers are derived midpoints (or documented one-sided rules). "
        f"Regionals informational: SkyWest — no guidance in latest filing; "
        f"Republic — full-year 2026 block hours ~880,000 (unchanged)."
    )

    comps = data["majors"].setdefault("components", {})
    data["majors"]["score"] = score
    data["majors"]["zone"] = zone_for(score)
    data["majors"]["guidance_active"] = True
    comps.update(
        {
            "yoy_weight": 0.135,
            "mom3_weight": 0.27,
            "fred_yoy_weight": 0.135,
            "fred_mom3_weight": 0.36,
            "guidance_weight": 0.10,
            "guidance_percentile": round(pct, 1),
            "bts_scored_as_of": data.get("bts_as_of", "2026-09"),
            "fred_scored_as_of": data.get("bts_as_of", "2026-09"),
            "fred_series_latest": data.get("fred_as_of", "2026-10"),
            "fred_align_note": (
                "FRED signals are aligned to the BTS score month. Latest published "
                "FRED month may be newer; same-month vs latest scoring is pending."
            ),
        }
    )
    cb = data["majors"].setdefault("capacity_baseline", {})
    cb["guidance_value_pct"] = round(mean_v, 4)
    cb["guidance_percentile"] = round(pct, 1)
    cb["guidance_aggregate"] = tile["guidance_aggregate"]
    cb["score_raw"] = round(raw, 4)
    cb["score_rounded"] = score
    cb["rounding_note"] = (
        "Majors score = round(M3_baseline*0.9 + guidance_percentile*0.1, 1); "
        "guidance_value is the mean of derived midpoints, labelled as such."
    )

    data["fred_scored_as_of"] = comps["fred_scored_as_of"]
    data["score_month_note"] = (
        f"Majors score month is {comps['bts_scored_as_of']} (BTS). "
        f"FRED factors use the observation aligned to that month; "
        f"series latest is {comps['fred_series_latest']}."
    )

    LATEST.write_text(json.dumps(data, indent=2) + "\n")
    print(f"mean={mean_v:.4f} pct={pct:.2f} raw={raw:.4f} score={score}")
    print(f"Wrote {LATEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
