# V1 Report Methodology

**Last updated:** November 28, 2026

## Purpose

V1 Report provides a data-driven view of the airline pilot hiring market through two gauges: **Majors** and **Entry-Level / Regionals**. Each gauge shows a 0-100 score and a zone (Ice Cold, Cold, Neutral, Warm, Hot) based on historical percentiles of publicly available data.

This is **not** a count of open positions or class dates. Majors combines an automated employment-trend reading with a sourced hiring-pace reading. Regionals combines regional headcount trends with posted recruiting bonuses.

## Majors Gauge

Majors is **50% employment trend + 50% hiring pace**. Capacity guidance stays on the Industry Guidance tile as information only and is **not** part of the score.

### Part A: Employment trend (automated)

**Sources**

1. **BTS Schedule P-1(a)** - Monthly carrier employment (full-time equivalent employees, all occupations)
   - Source: U.S. Department of Transportation, Bureau of Transportation Statistics
   - URL: https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF
   - Lag: ~6 weeks
   - Note: All employees, not pilots only

2. **FRED CES4348100001** - All Employees, Air Transportation (thousands, seasonally adjusted)
   - Source: U.S. Bureau of Labor Statistics via Federal Reserve Economic Data
   - URL: https://fred.stlouisfed.org/series/CES4348100001
   - Lag: ~1 month
   - Note: Industry-wide air transportation employment, not pilots only

**Carrier coverage:** American (AA + US Airways + America West), Delta (DL + Northwest), United (UA + Continental), Southwest (WN + AirTran), Alaska (AS + Virgin America + Hawaiian), JetBlue (B6), Spirit (NK), Frontier (F9), Allegiant (G4).

**Shutdown filter:** Carriers that collapse below 20% of their trailing 12-month peak are excluded from that point forward (sticky). This is how Spirit drops out after its May 2026 shutdown instead of dragging down the aggregate.

**How it is scored**

1. Compute BTS majors-panel year-over-year headcount change and FRED year-over-year change.
2. Score each YoY reading as a percentile against a **fixed 1990-2019 reference distribution** (not a rolling 10-year window). The boom years after 2019 do not redefine "normal."
3. Average the two percentiles with equal weight.

FRED uses its own latest month (typically BTS month + 1 when published). Factor cards and `latest.json` label `bts_scored_as_of` and `fred_scored_as_of` separately.

**Why a fixed baseline:** A trailing 10-year window dominated by 2021-23 recovery made ordinary post-boom hiring look artificially cold. The 1990-2019 window is the pre-pandemic reference used for Part A.

### Part B: Hiring pace

**What it measures:** Year-to-date pilot hires at Delta, United, and American, each annualized by day-of-year of its as-of date, summed, then scored as a percentile against ALPA/FAPA published annual major-hiring totals.

**Reference totals** (stored in `data/alpa_majors_hiring_annual.json`):

| Year / observation | Hires | Notes |
|--------------------|------:|-------|
| 2016-2019 | ~4,600/yr | Published average applied to each year |
| 2022-2023 | 25,553 combined | Split across the two peak years |
| 2024 | 4,834 | Published annual total |
| 2025 | 4,509 | Published annual total |
| Trailing 12 months ending July 2026 | 3,863 | Published annual-rate observation in the reference set |

Source: [ALPA, Pilot Employment Trends (Oct 13, 2026)](https://www.alpa.org/articles/2026/10/pilot-employment-trends-outlook-remains-strong).

**Inputs** live in `data/majors_hiring_pace.json` with per-carrier YTD hires, as-of date, source URL, and `source_type`:

| source_type | Meaning |
|-------------|---------|
| `official` | Carrier newsroom / official release |
| `union` | Union / MEC publication |
| `recruiter` | Named recruiter post with a concrete figure |
| `forum` | Never scored |

Prefer official, then union, then recruiter. **Never** use forum numbers. **Never** scrape Vectors To Hired, FAPA, SkyWest, or Airbus pages.

**Weekly pipeline:** Part B values are AI-DRAFTED into Derek's approval email (`pipeline/draft_hiring_pace.py`) when hire counts change. There is no silent manual entry path for new figures. If a newer sourced figure cannot be found, the prior value is carried forward and flagged loudly. Numbers are never invented.

**History note:** Where monthly hire counts are unavailable, Part B history uses the ALPA annual total for that year (same percentile vs the fixed reference). Gaps appear for years without a published ALPA total (for example 2020-21). The live `majors_hiring_pace.json` reading covers the current year.

### Combined Majors score

```
Majors = 0.5 × EmploymentTrend + 0.5 × HiringPace
```

Both halves must be present for a valid reading.

### What It Isn't

- **Not pilot-only employment for Part A.** BTS P-1(a) is all carrier employees. FRED is all air transportation workers. Part B supplies the pilot-hire signal.
- **Not a trailing 10-year percentile.** Part A uses a fixed 1990-2019 baseline.
- **Not capacity guidance.** Forward-looking ASM guidance remains an informational tile only.

### Labels for older periods

Do not describe 2018-19 as uniquely "hot" or 2024-25 as uniquely "cold" under this formula. Those labels belonged to the retired M3 trailing-10y / momentum variant. Under the current method, readings are judged against the fixed Part A baseline and ALPA hiring totals, not against a window dominated by the 2021-23 boom.

Legacy M3 fixture tests remain in the repo for regression of the old function only; they are not the production Majors reading.

## Regionals Gauge (v2 - Bonus + Minimums)

### Data Sources

**Regional airline recruiting pages** - Publicly posted hiring bonuses, minimums, and class dates from:
- Endeavor Air (9E)
- Envoy Air (MQ)
- Piedmont Airlines (PT)
- Mesa Airlines (YV)
- PSA Airlines (OH)
- Republic Airways (YX)

**Live fetching:** Pages are fetched weekly via HTTP (static pages) or Playwright (client-rendered pages). Respects robots.txt crawl-delay (Piedmont: 10 seconds). Snapshots are saved with timestamps.

**Not included:**
- **SkyWest:** Terms of Use prohibit automated data collection / data mining / compiling a directory without written permission
- **FAPA:** Not yet granted permission (empty slot for later)
- **Vectors To Hired:** Not allowed

**Historical data (2015-2023):** Wayback Machine snapshots (seeding only, not used in live monthly fetch).

### Scoring Formula (v2)

The regionals score is a **weighted combination** of:
1. **Bonus index** (primary, 85% weight) - expanding percentile of median posted bonus
2. **Minimums** (secondary, 15% weight) - lower minimums = hotter (NOT BACKTESTED)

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

**CAVEAT:** The minimums component is a heuristic, **NOT backtested**. It is included as a light signal (15% weight) but should be treated as experimental. The bonus index (85% weight) is the validated signal from the backtest.

Production Regionals also use a constant-panel BTS regional headcount base (YoY 30% / 3-mo momentum 70%) with a bonus overlay; see the site copy and `scoring_regionals_unified.py`.

### Insufficient Data Handling

If fewer than **3 carriers** post bonuses in a given month, the gauge shows **"Insufficient Data"** rather than a score. This threshold prevents spurious readings from thin coverage.

### Backtest (Bonus Only)

The bonus index (RA) passed the round-2 backtest on Wayback snapshots. See `data/historical/r2_regional.csv`.

**The minimums component was NOT part of the backtest.**

### What It Isn't

- **Not comprehensive.** Only 6 of ~20 regional carriers are tracked. SkyWest (the largest) is excluded due to their terms.
- **Not guaranteed pay.** Posted bonuses are what carriers advertise publicly, not necessarily what every new hire receives.
- **SkyWest / FAPA / Vectors To Hired are not scraped.**

## Zones

Both gauges use the same zone boundaries:

| Score | Zone | Color |
|-------|------|-------|
| 0-19 | Ice Cold | Dark Blue |
| 20-39 | Cold | Blue |
| 40-59 | Neutral | Gray |
| 60-79 | Warm | Amber |
| 80-100 | Hot | Red |

For Majors Part A, a score near 50 means the current YoY change sits near the middle of the 1990-2019 reference, not "average of the last 10 years."

## Pilot Score

Pilot score is reader sentiment, shown separately, not part of the official score.

- Starts each month at the published official gauge score.
- Higher +0.5, Lower -0.5, clamped 0-100.
- One vote per gauge per browser per week (localStorage/cookie) plus a hashed-IP limit server-side.
- Month-end snapshots are stored for later metric use and are not scored.

## Update Frequency

- **Pipeline cadence:** Weekly (Monday morning ET). The site always shows a fresh "checked as of" date after each run.
- **Majors Part A (employment trend):** BTS P-1(a) and FRED are monthly releases, so this half of the Majors gauge normally only moves when a new BTS or FRED month lands.
- **Majors Part B (hiring pace):** Checked weekly. Sourced YTD hire-count changes go to Derek for approval before publish.
- **Regionals:** Checked weekly against recruiting pages (bonus, minimums, class dates).
- **Approval email:** Sent only when something materially changed (any gauge score, a new BTS/FRED month, a hiring-pace hire count, or a regional bonus/minimum/class-date change). If nothing changed, no email; the run auto-publishes a no-change refresh of the checked-as-of timestamp.
- **Source breaks:** Health-check failures always email loudly, whether or not gauge readings changed.

## Limitations

1. **Lag:** BTS data lags ~6 weeks, FRED lags ~1 month. Part A reflects conditions 1-2 months ago.
2. **All employees for Part A:** A carrier hiring mechanics and flight attendants but not pilots can still move Part A. Part B is the pilot-hire counterweight.
3. **Part B coverage:** Only Delta, United, and American YTD hires. ALPA reference totals cover a broader majors set.
4. **Sparse regional data:** Only 6 carriers tracked; SkyWest excluded by terms.
5. **No airline guidance in the Majors score:** Forward-looking capacity lines on the guidance tile are informational.

## Sources and Attribution

- **BTS Schedule P-1(a):** Public domain U.S. government data (Department of Transportation)
- **FRED CES4348100001:** Public domain Federal Reserve data (Bureau of Labor Statistics source)
- **ALPA / FAPA annual hiring totals:** Cited from ALPA's published employment-trends article
- **Carrier hire figures:** Dated official, union, or recruiter sources listed in `data/majors_hiring_pace.json`
- **Regional recruiting pages:** Publicly posted information, cited with link + date
- **Historical Wayback snapshots:** From archive.org, used for research purposes only (non-commercial)

## Notes

This page is information, not career advice. Data is provided as-is from public sources. The gauge is based on publicly available employment data, published hiring totals, and recruiting page postings, not inside information or non-public guidance.

## Questions

Methodology questions: info@logifi.io

**Brought to you by [Logifi](https://logifi.io)** - See how close you are to your mins. Free pilot logbook.
