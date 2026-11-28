# V1 Report

A standalone static site showing airline pilot hiring market conditions as two 0-100 hot/cold gauges (Majors, Regionals) based on government employment data and regional carrier postings.

**Live Site:** [v1report.vercel.app](https://v1report.vercel.app) (production domain `v1report.com` pending DNS cutover)

## Overview

V1 Report provides a data-driven view of the pilot hiring market through two gauges:

- **Majors Gauge**: Based on BTS Schedule P-1(a) employment data and FRED air transportation employment series, weighted toward 3-month momentum
- **Regionals Gauge**: Based on posted hiring bonuses from regional airline recruiting pages

**Current Scores (as of latest data):**
- Majors: 17.4 (Ice Cold) — BTS through 2026-09, FRED through 2026-10
- Regionals: 0.0 (Ice Cold) — $15k bonus index, 1 carrier posting

## Quick Start

### Prerequisites

- **Python 3.12+** for the pipeline
- **Node.js 18+** for the site
- **FRED API Key** (free from https://fredaccount.stlouisfed.org)
- **Resend API Key** (for approval emails)
- **Playwright** (for browser-based fetching)

### Setup

1. **Clone and install Python dependencies:**

```bash
pip install -r requirements.txt
playwright install chromium  # For browser-based fetching
```

2. **Install site dependencies:**

```bash
cd site
npm install
cd ..
```

3. **Set required secrets:**

```bash
# For local testing (DO NOT COMMIT)
export FRED_API_KEY="your_32_char_key"
export RESEND_API_KEY="re_..."
export APPROVAL_SECRET="random_secure_string"
export V1_FROM_EMAIL="v1report@logifi.io"  # or your verified domain
export V1_TO_EMAIL="derek.farmer@logifi.io"
```

For GitHub Actions, add these as repository secrets.

4. **Run tests:**

```bash
pytest tests/test_scoring_fixtures.py -v
```

5. **Build the site locally:**

```bash
# Generate latest.json from historical data
python3 pipeline/publish_data.py

# Build Next.js site (pages are statically generated; API routes need next start)
cd site
npm run build
npm run start
# Visit http://localhost:3000
```

List signup lives in the header and posts to `/api/subscribe` (Resend Audience, double opt-in).

## Repository Structure

```
V1Report/
├── pipeline/              # Data fetching and scoring
│   ├── scoring_core.py    # M3 majors, RA regionals (ported from backtest)
│   ├── data_loader.py     # Historical data loading
│   ├── fetch_bts.py       # BTS P-1(a) fetcher
│   ├── fetch_fred.py      # FRED API client
│   ├── fetch_regionals.py # Regional recruiting pages (HTTP + Playwright)
│   ├── extract_regionals.py # Bonus/minimums extraction
│   ├── publish_data.py    # Generate latest.json for site
│   └── sources.yml        # Regional carrier source config
├── data/
│   ├── historical/        # Seeded data (p1a.csv, fred.csv, fixtures)
│   ├── snapshots/         # Fetched source snapshots (timestamped)
│   ├── drafts/            # Unpublished monthly drafts
│   └── published/         # Published JSON (optional, also in site/public)
├── site/                  # Next.js static site
│   ├── app/               # Pages and layout
│   ├── components/        # Gauge, HistoryChart, etc.
│   ├── lib/               # Types and utilities
│   └── public/data/       # latest.json (read by site)
├── tests/                 # Pytest fixtures and scoring tests
├── .github/workflows/     # GitHub Actions (weekly draft, source watch, publish)
├── METHODOLOGY.md         # Public methodology (also on site)
└── README.md              # This file
```

## Pipeline Overview

### Weekly Update Flow

1. **Fetch** (GitHub Actions cron, Mondays ~10 AM ET):
   - BTS P-1(a) latest via ASP.NET form POST
   - FRED CES4348100001 via API
   - Regional recruiting pages (HTTP or Playwright, respects crawl-delay)
   - Snapshot raw HTML to `data/snapshots/<carrier>/<timestamp>/`

2. **Score**:
   - Majors: employment trend + hiring pace
   - Regionals: BTS base + bonus overlay

3. **Change detection** vs last published `latest.json`:
   - Material if any gauge score, BTS/FRED month, hiring-pace hire count, or regional bonus/minimum/class date changed
   - Timestamps alone do not count

4. **If nothing changed**:
   - Do not email
   - Auto-publish a no-change refresh of `checked_as_of` so the site shows it was checked this week

5. **If something changed (approval flow unchanged)**:
   - Send ONE email via Resend to `V1_TO_EMAIL` with scores, table, excerpts, and what changed
   - Derek Approves (signed link) or Replies with fixes
   - On approval, publish `site/public/data/latest.json` and Vercel deploys

BTS and FRED are monthly sources, so the employment trend normally only moves when a new month lands.

### Source Health Check (Weekly)

GitHub Actions weekly job fetches all sources and checks for breaks. If a source fails (404, schema change, etc.), send a **loud alert email** to Derek (always, even when readings did not change). A single regional page failure does not block publish, but official series breaks do.

## Scoring Methods

### Majors (M3)

**Formula:** Weighted average of trailing-10y percentiles (all 4 required):
- BTS P-1(a) EMPFTE year-over-year: 15%
- BTS P-1(a) EMPFTE 3-month momentum: 30%
- FRED CES4348100001 year-over-year: 15%
- FRED CES4348100001 3-month momentum: 40%

**Shutdown filter:** Carriers that collapse below 20% of their trailing 12-month peak are masked (Spirit, etc.).

**Backtest:** Passed round-2 month-level test (share of expected-hot months ≥ 50, expected-cold months < 50). See `data/historical/r2_variants_monthly.csv` for fixture.

### Regionals (RA)

**Formula:** Expanding-window percentile of the median posted bonus across carriers, forward-filled up to 6 months. Minimum 18 months of history required.

**Backtest:** Passed round-2 on Wayback snapshots (2015-2026). See `data/historical/r2_regional.csv` for fixture.

**Live carriers:** Endeavor, Envoy, Piedmont, Mesa, PSA, Republic. **Not SkyWest** (terms prohibit automated collection). **Not FAPA** (not yet granted permission — empty slot for later).

**Hiring minimums:** Shown in table but NOT scored (not backtested).

### Zones

- 0-19: Ice Cold
- 20-39: Cold
- 40-59: Neutral
- 60-79: Warm
- 80-100: Hot

## Regional Source Notes

| Carrier | Fetch Mode | Crawl-Delay | ToS Restriction |
|---------|------------|-------------|-----------------|
| **Endeavor** | HTTP | 0s | No restriction found |
| **Envoy** | Playwright (Akamai) | 0s | ⚠️ Commercial reuse restricted — SHORT FACTS only |
| **Piedmont** | HTTP | **10s** | Crawl-delay 10 |
| **Mesa** | Playwright (Squarespace) | 0s | No restriction |
| **PSA** | Playwright (Akamai) | 0s | ⚠️ Commercial reuse restricted — SHORT FACTS only |
| **Republic** | Playwright (React) | 0s | Always include even if none posted |
| ~~SkyWest~~ | ❌ Skip | — | Terms prohibit robots/data mining |
| ~~FAPA~~ | ❌ Skip | — | Not yet granted permission |

Envoy and PSA: Extract short cited facts only (bonus amount, pay rate, minimums), link to source with date. Do not reproduce marketing copy.

Republic: Always include in table even if "none posted".

## Secrets Required

Add these as GitHub Actions secrets and in your local `.env` (DO NOT COMMIT):

| Secret | Description | How to Obtain |
|--------|-------------|---------------|
| `FRED_API_KEY` | FRED API key (32 chars) | Free account at https://fredaccount.stlouisfed.org |
| `RESEND_API_KEY` | Resend API key (approval email + list signup) | https://resend.com/api-keys |
| `RESEND_AUDIENCE_ID` | Resend Audience/Segment id for V1 Report subscribers | https://resend.com/audiences (create "V1 Report") |
| `APPROVAL_SECRET` | Random string for signing approval links | `openssl rand -hex 32` |
| `SUBSCRIBE_TOKEN_SECRET` | HMAC secret for confirm/unsubscribe links (falls back to `APPROVAL_SECRET`) | `openssl rand -hex 32` |
| `V1_FROM_EMAIL` | Sender email (must be verified in Resend) | Currently `info@logifi.io` |
| `V1_TO_EMAIL` | Recipient for approvals and alerts | `derek.farmer@logifi.io` |
| `NEXT_PUBLIC_APP_URL` | Public site URL used in confirm links | `https://v1report.com` |
| `SUPABASE_URL` | Supabase project URL for pilot-score voting | Project Settings → API |
| `SUPABASE_SERVICE_ROLE_KEY` | Server secret key (prefer new `sb_secret_...`; legacy JWT `service_role` also works). Never expose to the browser. | Project Settings → API Keys |
| `SUPABASE_SECRET_KEY` | (optional alias) Same as above if you prefer the new env name | Project Settings → API Keys |
| `VOTE_IP_HASH_SALT` | (optional) Salt for hashing voter IPs; falls back to subscribe/approval secrets | `openssl rand -hex 16` |
| `VERCEL_TOKEN` | (optional) Vercel deploy hook | https://vercel.com/account/tokens |

Add `RESEND_API_KEY`, `RESEND_AUDIENCE_ID`, `V1_FROM_EMAIL`, and `SUBSCRIBE_TOKEN_SECRET` (or `APPROVAL_SECRET`) on the Vercel project `v1-report` (Production + Preview). Missing signup env vars make `/api/subscribe` return a friendly 503; the page still loads.

**Pilot score voting:** Apply `supabase/migrations/20261128180000_pilot_scores.sql` in a Supabase project (free tier is enough), then set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` on Vercel (Production + Preview). Missing those env vars hide the Pilot score widget; the official gauges still load.

**Current state:** Prefer `info@logifi.io` / `v1report@logifi.io` on the verified `logifi.io` Resend domain until `v1report.com` is added in Resend.

## GitHub Actions Workflows

Three workflows in `.github/workflows/`:

1. **`weekly-draft.yml`** — Runs Mondays at 10 AM ET. Fetches all sources, scores, diffs vs last publish. Emails Derek only when something changed (no auto-publish of new readings). No-change runs auto-publish `checked_as_of` only.

2. **`source-watch.yml`** — Runs weekly (Mondays 9 AM ET). Health-checks all sources. If a source breaks, sends a loud alert email. No scoring or publish.

3. **`publish.yml`** — Triggered by approval link or manual `workflow_dispatch`. Writes `site/public/data/latest.json`, commits, pushes. Vercel auto-deploys.

**Dry-run mode:** Until secrets are set, workflows log the email body instead of sending. Set `DRY_RUN=true` to test.

## Testing

```bash
# Run all scoring fixture tests
pytest tests/test_scoring_fixtures.py -v

# Test that M3 and RA match backtest
pytest tests/test_scoring_fixtures.py::TestMajorsM3Fixture -v
pytest tests/test_scoring_fixtures.py::TestRegionalsBonusFixture -v

# See current scores
pytest tests/test_scoring_fixtures.py::TestCurrentScores -v -s

# Subscribe validation + endpoint unit tests
cd site && npm run test:unit && cd ..

# Playwright (build site first)
cd site && npm run build && cd ..
npx playwright test
```

Monthly subscriber broadcast is stubbed only: `python3 pipeline/send_monthly_update.py` (never sends).

**Expected results:**
- M3 matches fixture within 0.5 points (max diff < 2.0)
- RA matches fixture within 0.5 points
- Current M3 majors: 17.4 (Sep 2026 BTS, Oct 2026 FRED)
- Current RA regionals: 0.0 ($15k, n=1)

## Deployment

**Preview:** Every PR builds a Vercel preview at `v1report-<hash>.vercel.app`

**Production:** Merge to `main` deploys to `v1report.vercel.app` (and eventually `v1report.com` after DNS cutover)

**DNS cutover steps (not done yet):**
1. Derek approves first real monthly draft
2. Derek verifies `v1report.vercel.app` is correct
3. In Squarespace DNS, point `v1report.com` A/CNAME to Vercel
4. Add `v1report.com` as a Vercel domain on the project
5. Add `v1report.com` as a verified Resend domain
6. Update `V1_FROM_EMAIL` secret to `v1report@v1report.com` (or `updates@v1report.com`)

## Development

```bash
# Local dev server (hot reload)
cd site
npm run dev
# Visit http://localhost:3000

# Regenerate latest.json from historical data
python3 pipeline/publish_data.py

# Fetch a single carrier (dry-run)
python3 pipeline/fetch_regionals.py --carriers endeavor --dry-run

# Extract from a snapshot
python3 pipeline/extract_regionals.py piedmont data/snapshots/piedmont/20261127_120000/landing.html
```

## Disclosure

The gauge is based on public data sources, not inside information. Data is provided as-is from public sources. This is information, not career advice.

## License & Attribution

Code: MIT (see LICENSE)

Data sources:
- BTS Schedule P-1(a): Public domain U.S. government data
- FRED CES4348100001: Public domain Federal Reserve data
- Regional recruiting pages: Publicly posted information, cited with link + date

Historical Wayback snapshots (2015-2023) are from archive.org for research purposes only.

## Questions / Support

This is Derek's project. For questions: derek.farmer@logifi.io

**Methodology:** See [METHODOLOGY.md](./METHODOLOGY.md) (also rendered on the site).

**Backtest:** See `/workspace/pilot-hiring-meter-backtest` (not in this repo; ask Derek).

**Brought to you by [Logifi](https://logifi.io)** — See how close you are to your mins. Free pilot logbook.
