# V1 Report Methodology

**Last updated:** November 27, 2026

## Purpose

V1 Report provides a data-driven view of the airline pilot hiring market through two gauges: **Majors** and **Entry-Level / Regionals**. Each gauge shows a 0-100 score and a zone (Ice Cold, Cold, Neutral, Warm, Hot) based on historical percentiles of publicly available data.

This is **not** a count of open positions or class dates. It is a percentile-based reading of employment trends and posted hiring incentives compared to the last 10 years.

## Majors Gauge (M3)

### Data Sources

1. **BTS Schedule P-1(a)** — Monthly carrier employment (full-time equivalent employees, all occupations)
   - Source: U.S. Department of Transportation, Bureau of Transportation Statistics
   - URL: https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF
   - Public domain U.S. government data
   - Lag: ~6 weeks (September 2026 published November 9, 2026)
   - **Note:** This is ALL employees (pilots, flight attendants, mechanics, ground staff, etc.), not pilots only

2. **FRED CES4348100001** — All Employees, Air Transportation (thousands, seasonally adjusted)
   - Source: U.S. Bureau of Labor Statistics via Federal Reserve Economic Data
   - URL: https://fred.stlouisfed.org/series/CES4348100001
   - Public domain Federal Reserve data
   - Lag: ~1 month (released with the Employment Situation report)
   - **Note:** Industry-wide air transportation employment, not pilots only

### Carrier Coverage

Majors panel includes: American (AA + US Airways + America West), Delta (DL + Northwest), United (UA + Continental), Southwest (WN + AirTran), Alaska (AS + Virgin America + Hawaiian), JetBlue (B6), Spirit (NK), Frontier (F9), Allegiant (G4).

**Shutdown filter:** Carriers that collapse below 20% of their trailing 12-month peak are excluded from that point forward (sticky). This is how Spirit drops out after its May 2026 shutdown instead of dragging down the aggregate.

### Scoring Formula

The majors score is a **weighted average** of four trailing-10-year percentile signals. All four signals must be present for a valid score (min_count=4).

**Weights (M3 "fast momentum" variant):**
- BTS year-over-year change: **15%**
- BTS 3-month momentum: **30%**
- FRED year-over-year change: **15%**
- FRED 3-month momentum: **40%**

**Per-factor months:** Each factor uses its own latest available observation. The score month is the latest BTS month. FRED factors use the latest published FRED month, which is typically **BTS month + 1** (BTS lags FRED). Historical rows use the same rule: for BTS month T, FRED signals come from month T+1 when that FRED month exists, otherwise same-month. Factor cards and `latest.json` label `bts_scored_as_of` and `fred_scored_as_of` separately.

**Percentile calculation:** For each signal, we compute the trailing 10-year (120-month) empirical percentile. The current month is in the window but excluded from the denominator. Formula:

```
percentile = 100 × (count of window values strictly < current) / (window length - 1)
```

Minimum 60 non-NaN observations required for a valid percentile.

**3-month momentum:** Ratio of the current 3-month average to the prior 3-month average, then percentile-transformed.

**Result:** A score of 50 means "at the 50th percentile of the last 10 years" for the weighted combination of signals. It is not a separately estimated "neutral" — it is the literal midpoint of recent history.

### Backtest

The M3 variant (shutdown filter, momentum-heavy weights) passed the round-2 backtest against dated hiring news:
- Expected-hot periods: 2018-19 (pilot shortage peak), 2022-23 (post-COVID restart)
- Expected-cold periods: 2020 (COVID freeze), 2024-25 (slowdown after MAX issues and bankruptcies)

**Test:** Share of expected-hot months ≥ 50, share of expected-cold months < 50. Passed.

The same-month M3 fixture (legacy alignment) reads "cold" in 2024-25 (yearly means 26.6 and 27.2) and "ice cold" for BTS September 2026 (17.4). Production history uses FRED lead (+1 month), so published Majors for BTS 2026-09 with FRED 2026-10 is warmer than the same-month fixture.

See `data/historical/r2_variants_monthly.csv` for the full backtest fixture.

### What It Isn't

- **Not pilot-only employment.** BTS P-1(a) is all carrier employees. FRED is all air transportation workers. Pilot-only data (BTS Schedule P-10) is annual and lags 12+ months, so it is not used in the monthly score.
- **Not new-hire starts.** The score reflects total employment trends, not hiring class sizes.
- **Not forward-looking.** It is based on data with a 1-6 week lag, not airline guidance or class schedules.

## Regionals Gauge (v2 - Bonus + Minimums)

### Data Sources

**Regional airline recruiting pages** — Publicly posted hiring bonuses, minimums, and class dates from:
- Endeavor Air (9E)
- Envoy Air (MQ)
- Piedmont Airlines (PT)
- Mesa Airlines (YV)
- PSA Airlines (OH)
- Republic Airways (YX)

**Live fetching:** Pages are fetched monthly via HTTP (static pages) or Playwright (client-rendered pages). Respects robots.txt crawl-delay (Piedmont: 10 seconds). Snapshots are saved with timestamps.

**Not included:**
- **SkyWest:** Terms of Use prohibit automated data collection / data mining / compiling a directory without written permission
- **FAPA:** Not yet granted permission (empty slot for later)
- **Vectors To Hired:** Not allowed

**Historical data (2015-2023):** Wayback Machine snapshots (seeding only, not used in live monthly fetch).

### Scoring Formula (v2)

The regionals score is a **weighted combination** of:
1. **Bonus index** (primary, 85% weight) — expanding percentile of median posted bonus
2. **Minimums** (secondary, 15% weight) — lower minimums = hotter ⚠️ **NOT BACKTESTED**

**Bonus component:**
1. Extract dollar amounts from HTML using regex + context matching
2. Take maximum per carrier-month
3. Compute **median** bonus across carriers posting
4. Forward-fill up to 6 months
5. **Expanding percentile** (minimum 18 months history)

**Minimums component (NOT BACKTESTED):**
- Extract total time requirements from recruiting pages
- Compute median TT requirement across carriers
- Score heuristic:
  - 500 TT → 90 (very hot, R-ATP programs)
  - 750 TT → 75
  - 1000 TT → 65
  - 1250 TT → 55
  - 1500 TT (ATP) → 50 (baseline)
  - 2000+ TT → 20-35 (cold)

**Combined score:** `(bonus_score × 0.85) + (minimums_score × 0.15)`

**⚠️ CAVEAT:** The minimums component is a heuristic, **NOT backtested**. It is included as a light signal (15% weight) but should be treated as experimental. The bonus index (85% weight) is the validated signal from the backtest.

### Insufficient Data Handling

If fewer than **3 carriers** post bonuses in a given month, the gauge shows **"Insufficient Data"** rather than a score. This threshold prevents spurious readings from thin coverage.

**Current state (November 2026):** Only 1 carrier (Mesa: $110k DEC bonus) posting. Result: **Insufficient Data** (need ≥3 for reliable score).

### Backtest (Bonus Only)

The bonus index (RA) passed the round-2 backtest on Wayback snapshots:
- 2018-19: High bonuses (warm/hot)
- 2020: Bonuses disappear (cold)
- 2022-23: Record bonuses (hot)
- 2024-25: Bonuses collapse (cold)

See `data/historical/r2_regional.csv` for the full backtest fixture.

**The minimums component was NOT part of the backtest.** It is a new addition for v2 based on the hypothesis that lower minimums indicate desperation/heat, but this relationship has not been validated against historical hiring outcomes.

### What It Isn't

- **Not comprehensive.** Only 6 of ~20 regional carriers are tracked. SkyWest (the largest) is excluded due to their terms.
- **Not guaranteed pay.** Posted bonuses are what carriers advertise publicly, not necessarily what every new hire receives (may require specific qualifications, timing windows, etc.).
- **Not minimums-adjusted.** A carrier lowering minimums (e.g. 500 TT → 250 TT) might signal desperation, but that is not scored. Only the dollar bonus is scored.

## Zones

Both gauges use the same zone boundaries:

| Score | Zone | Color |
|-------|------|-------|
| 0-19 | Ice Cold | Dark Blue |
| 20-39 | Cold | Blue |
| 40-59 | Neutral | Gray |
| 60-79 | Warm | Amber |
| 80-100 | Hot | Red |

The **50 line** (midpoint of Neutral) is the 50th percentile of each signal's trailing history, not a subjectively chosen "neutral." If the market is at the 50th percentile vs the last 10 years, it is in the middle of Neutral.

## Update Frequency

- **Majors:** Monthly, after BTS P-1(a) and FRED releases (typically 1st week of month)
- **Regionals:** Monthly, after fetching carrier recruiting pages (typically 1st of month)
- **Approval required:** Derek Farmer reviews each month's draft (scores, bonus/minimum changes, excerpts) before it publishes. No silent auto-publish.

## Limitations

1. **Lag:** BTS data lags ~6 weeks, FRED lags ~1 month. The score reflects conditions 1-2 months ago, not today.
2. **All employees, not pilots only:** BTS P-1(a) is total carrier headcount. A carrier hiring mechanics and flight attendants but not pilots will still move the gauge.
3. **Sparse regional data:** Only 6 carriers tracked, often fewer posting at once. The 2024-26 index is thin (1 carrier).
4. **No class dates or open positions:** The score is based on employment trends and bonuses, not advertised vacancies.
5. **No airline guidance in the score:** Forward-looking capacity lines on the guidance tile are informational unless an approved scoring component is active for Majors.

## Backtest Summary

| Variant | Description | Pass/Fail | Notes |
|---------|-------------|-----------|-------|
| **M3** | Majors: shutdown filter, momentum-heavy (15/30/15/40) | ✓ PASS | Matches dated hiring news (2020 freeze, 2021 restart, 2024 slowdown) |
| **RA** | Regionals: expanding bonus index | ✓ PASS | Matches 2022 peak, 2024-25 collapse |

Both gauges reproduced expected hot/cold periods in the round-2 backtest (2015-2026).

**Fixture tests:** Production scoring must match the backtest CSVs (`r2_variants_monthly.csv`, `r2_regional.csv`) within ±0.5 points. This is verified in `tests/test_scoring_fixtures.py`.

## Sources and Attribution

- **BTS Schedule P-1(a):** Public domain U.S. government data (Department of Transportation)
- **FRED CES4348100001:** Public domain Federal Reserve data (Bureau of Labor Statistics source)
- **Regional recruiting pages:** Publicly posted information, cited with link + date. Envoy and PSA Terms of Use restrict commercial reuse → we extract SHORT FACTS only and cite the source.
- **Historical Wayback snapshots:** From archive.org, used for research purposes only (non-commercial).

## Notes

This page is information, not career advice. Data is provided as-is from public sources. The gauge is based on publicly available employment data and recruiting page postings, not inside information or non-public guidance.

## Questions

Methodology questions: info@logifi.io

**Brought to you by [Logifi](https://logifi.io)** — See how close you are to your mins. Free pilot logbook.
