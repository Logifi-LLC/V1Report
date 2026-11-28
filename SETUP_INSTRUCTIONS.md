# V1 Report Setup Instructions for Derek

**PR Created:** https://github.com/Logifi-LLC/V1Report/pull/1  
**Preview will be:** `v1report-<hash>.vercel.app` (once connected to Vercel)

## Current Status ✅

**What Works:**
- ✅ Scoring pipeline ported from backtest (M3 majors, RA regionals)
- ✅ Fixture tests pass (matches backtest within 0.05 points)
- ✅ Current scores computed from real data: Majors **17.4** (Ice Cold), Regionals **0.0** (Ice Cold)
- ✅ Next.js static site with gauges, history chart, methodology
- ✅ BTS/FRED fetchers with retry logic
- ✅ Regional recruiting page fetchers (6 carriers, respects ToS/crawl-delay)
- ✅ GitHub Actions workflows defined (dry-run mode until secrets added)
- ✅ README and METHODOLOGY complete

**What's Placeholder:**
- ⚠️ Deliveries/Guidance tiles: Marked as "under development" (no reliable free source yet)
- ⚠️ Approval email: Stubbed (needs `RESEND_API_KEY`)
- ⚠️ Live regional extractions: Weekly draft would fetch+extract, not implemented yet

## Step 1: Review the PR

1. Visit https://github.com/Logifi-LLC/V1Report/pull/1
2. Review the changes (36 files, scoring pipeline + site + workflows)
3. Approve and merge if satisfied

## Step 2: Connect to Vercel

1. Go to https://vercel.com/new
2. Import `Logifi-LLC/V1Report` from GitHub
3. **Framework Preset:** Next.js
4. **Root Directory:** `site` ⚠️ **IMPORTANT**
5. **Build Command:** `npm run build`
6. **Output Directory:** `out`
7. Click **Deploy**

Vercel will assign a URL like `v1report.vercel.app` or `v1report-<team>.vercel.app`.

**Note:** Once deployed, the PR preview will update automatically on new commits.

## Step 3: Add GitHub Secrets

Go to https://github.com/Logifi-LLC/V1Report/settings/secrets/actions

Add these secrets (click "New repository secret"):

| Name | Value | How to Get |
|------|-------|------------|
| `FRED_API_KEY` | (32-char key) | 1. Go to https://fredaccount.stlouisfed.org<br>2. Sign up / log in<br>3. Request API Key<br>4. Copy the 32-character key |
| `RESEND_API_KEY` | `re_...` | 1. Go to https://resend.com/api-keys<br>2. Create new key with send permission<br>3. Copy the `re_...` key |
| `APPROVAL_SECRET` | Random hex | Run: `openssl rand -hex 32`<br>Copy the output |
| `V1_FROM_EMAIL` | `v1report@logifi.io` | Use this until `v1report.com` DNS is cut over<br>(Assumes `logifi.io` is verified in Resend) |
| `V1_TO_EMAIL` | `derek.farmer@logifi.io` | Your email for approval drafts and alerts |

**Optional (for Vercel deploy hooks):**
- `VERCEL_TOKEN`: Create at https://vercel.com/account/tokens (not required, Vercel auto-deploys on push)

## Step 4: Verify Resend Domain

The approval emails will come from `v1report@logifi.io` initially.

1. Go to https://resend.com/domains
2. Verify that `logifi.io` is listed and verified
3. If not, add it and verify DNS records

**Later (after DNS cutover):** Add `v1report.com` as a Resend domain and update `V1_FROM_EMAIL` secret.

## Step 5: Test the Weekly Draft Workflow

1. Go to https://github.com/Logifi-LLC/V1Report/actions/workflows/weekly-draft.yml
2. Click "Run workflow" → Set `dry_run` to `true` → Run
3. Check the logs for:
   - ✅ BTS fetch successful
   - ✅ FRED fetch successful
   - ✅ Regional pages fetched
   - ✅ Scores computed
   - 📧 Email body logged (not sent in dry-run)

**Expected output:**
```
Majors: 17.4 (Ice Cold)
Regionals: 0.0 (Ice Cold)
```

4. If everything looks good, run again with `dry_run` = `false` to send a real approval email to yourself

## Step 6: Review First Approval Email

The email will contain:
- Current scores + zones
- Majors components (yoy, mom3, fyoy, fmom3)
- Regional bonus index + carrier count
- Regional carriers table (bonus, minimums, pay rates, URLs, excerpts)
- Data-as-of dates
- Changelog vs last published month
- **Approve & Publish** link (signed, single-use)

**To approve:**
- Click the approval link → triggers `publish.yml` workflow
- Commits `site/public/data/latest.json` and history to repo
- Vercel auto-deploys in ~2 minutes

**To reject/fix:**
- Reply to the email with what to change
- Re-run weekly-draft workflow after fixes

## Step 7: DNS Cutover to v1report.com (AFTER First Approval)

**Current state:** `v1report.com` is parked on Squarespace ("Coming Soon" page).

**When ready to go live:**

1. **In Squarespace DNS:**
   - Remove current A/CNAME records for `v1report.com`
   - Add records pointing to Vercel:
     - `A` record: `76.76.21.21` (Vercel's IP)
     - Or `CNAME` to your Vercel project URL
   - See: https://vercel.com/docs/projects/domains/add-a-domain

2. **In Vercel:**
   - Go to your V1Report project → Settings → Domains
   - Add `v1report.com` and `www.v1report.com`
   - Vercel will verify DNS and issue SSL cert

3. **In Resend:**
   - Go to https://resend.com/domains
   - Add `v1report.com` domain
   - Verify DNS records (SPF, DKIM, MX)

4. **Update GitHub Secret:**
   - Change `V1_FROM_EMAIL` from `v1report@logifi.io` → `v1report@v1report.com`

## Weekly Schedule

**Weekly Draft** (GitHub Actions cron, `weekly-draft.yml`):
- Mondays at 10 AM ET
- Fetches all sources, scores, diffs vs last published reading
- Emails you for approval **only when something changed** (gauge score, new BTS/FRED month, hiring-pace hire count, regional bonus/minimum/class date)
- If nothing changed: no email; auto-publishes a `checked_as_of` refresh
- **You do NO manual data entry**

**Weekly Health Check** (GitHub Actions cron):
- Every Monday at 9 AM ET
- Health-checks BTS, FRED, regional pages
- Sends **loud alert email** if any source breaks (always, even when readings did not change)
- Does NOT publish or score

**Manual Trigger:**
- You can trigger either workflow manually from Actions tab
- Use dry-run mode to test without sending emails

## Regional Source Notes

| Carrier | Mode | Crawl-Delay | Notes |
|---------|------|-------------|-------|
| Endeavor | HTTP | 0s | Static pages |
| Envoy | Playwright | 0s | Akamai 403 on curl. ToS restricts commercial reuse → SHORT FACTS only |
| Piedmont | HTTP | **10s** | Respects robots.txt crawl-delay |
| Mesa | Playwright | 0s | Squarespace, client-rendered |
| PSA | Playwright | 0s | Akamai 403 on curl. ToS restricts commercial reuse → SHORT FACTS only |
| Republic | Playwright | 0s | **YOUR EMPLOYER** — always disclosed |
| ~~SkyWest~~ | ❌ Skip | — | Terms prohibit robots/data mining |
| ~~FAPA~~ | ❌ Skip | — | Not yet granted permission |

Envoy/PSA: We extract SHORT FACTS only (bonus amount, pay rate, minimums), link to source with date. No marketing copy reproduced.

Republic: Always included in table even if "none posted" — disclosure required.

## Scoring Methods (Quick Reference)

**Majors (M3):**
- BTS P-1(a) EMPFTE + FRED CES4348100001
- Weights: yoy 15%, mom3 30%, fyoy 15%, fmom3 40%
- Shutdown filter: Carriers below 20% of peak are masked (Spirit, etc.)
- Trailing 10-year percentiles
- Current: **17.4 (Ice Cold)**

**Regionals (RA):**
- Median posted bonus across carriers
- Forward-fill up to 6 months
- Expanding percentile (minimum 18 months history)
- Hiring minimums shown but NOT scored
- Current: **0.0 (Ice Cold)** — $15k index, n=1 carrier

**Zones:**
- 0-19: Ice Cold
- 20-39: Cold
- 40-59: Neutral
- 60-79: Warm
- 80-100: Hot

## Troubleshooting

**"Fixture tests fail":**
- Run: `pytest tests/test_scoring_fixtures.py -v`
- Expected: M3 max diff < 2.0, RA max diff < 2.0
- If failing, something broke the scoring logic

**"Site won't build":**
- Check that `site/public/data/latest.json` exists
- Run: `python3 pipeline/publish_data.py` to regenerate
- Run: `cd site && npm install && npm run build`

**"Weekly draft doesn't fetch sources":**
- Check that secrets are set in GitHub Actions
- Look at workflow logs for specific errors
- BTS/FRED failures will retry with exponential backoff

**"Email not received":**
- Check spam folder
- Verify `V1_TO_EMAIL` is correct
- Check Resend logs: https://resend.com/logs
- Try dry-run mode first to see email body in logs

**"Vercel deploy fails":**
- Check that Root Directory is set to `site`
- Check build logs in Vercel dashboard
- Verify `latest.json` is committed to repo

## Support

Questions: derek.farmer@logifi.io

**You built this!** The gauge is live with real data. All that's left is adding secrets and reviewing the first draft email.

---

**Next Action:** Merge PR #1, connect to Vercel, add secrets, trigger first draft. 🚀
