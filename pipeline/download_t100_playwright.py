#!/usr/bin/env python3
"""
Download BTS T-100 Domestic Segment (U.S. Carriers) via Playwright.

Source form:
  https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4+Pn44vr45

For each available year from 2016 through the latest year on the form:
  - select the year and All Months
  - select fields UNIQUE_CARRIER, YEAR, QUARTER, MONTH, SEATS, DISTANCE, DEPARTURES_PERFORMED
  - download ZIP, unzip, keep rows for majors panel carriers only

Outputs:
  data/t100_raw/t100_{year}.csv
  data/t100_raw/t100_{year}.zip
  data/t100_raw.csv  (combined filtered rows)
  data/t100_download_meta.json
  data/t100_download_failure.txt  (on failure)

Never invents values. Exits non-zero if no real data was obtained.
"""
from __future__ import annotations

import asyncio
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "t100_raw"
COMBINED_CSV = ROOT / "data" / "t100_raw.csv"
META_JSON = ROOT / "data" / "t100_download_meta.json"
FAILURE_FILE = ROOT / "data" / "t100_download_failure.txt"

SOURCE_URL = (
    "https://www.transtats.bts.gov/DL_SelectFields.aspx"
    "?gnoyr_VQ=FIM&QO_fu146_anzr=Nv4+Pn44vr45"
)
HOMEPAGE = "https://www.transtats.bts.gov/"

# Spirit (NK) excluded by design
MAJORS = {"AA", "UA", "DL", "WN", "AS", "B6"}
FIELDS = [
    "UNIQUE_CARRIER",
    "YEAR",
    "QUARTER",
    "MONTH",
    "SEATS",
    "DISTANCE",
    "DEPARTURES_PERFORMED",
]
YEAR_START = 2016
YEAR_END_TRY = 2026


def write_failure(message: str) -> None:
    FAILURE_FILE.parent.mkdir(parents=True, exist_ok=True)
    FAILURE_FILE.write_text(
        f"T-100 download failed at {datetime.now(timezone.utc).isoformat()}\n"
        f"Source: {SOURCE_URL}\n\n{message}\n",
        encoding="utf-8",
    )
    print(f"FAILURE written to {FAILURE_FILE}", file=sys.stderr)


async def prepare_form(page, year: str) -> None:
    await page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=90000)
    await page.wait_for_selector("#cboYear", timeout=60000)
    await page.select_option("#cboYear", year)
    await page.select_option("#cboPeriod", "All")
    # Clear non-meta field checkboxes, then enable required fields via DOM
    # (avoids ASP.NET postback on invisible/meta controls).
    await page.evaluate(
        """(fields) => {
          document.querySelectorAll('input[type=checkbox]').forEach(el => {
            const id = el.id || '';
            if (id.startsWith('chk')) return;
            el.checked = false;
          });
          for (const id of fields) {
            const el = document.getElementById(id);
            if (el) el.checked = true;
          }
        }""",
        FIELDS,
    )
    missing = await page.evaluate(
        """(fields) => fields.filter(id => !document.getElementById(id))""",
        FIELDS,
    )
    if missing:
        raise RuntimeError(f"Missing field checkboxes on form: {missing}")


async def download_year(page, year: int, out_dir: Path) -> Path:
    year_s = str(year)
    print(f"Downloading year {year_s}...")
    await prepare_form(page, year_s)
    zip_path = out_dir / f"t100_{year_s}.zip"
    async with page.expect_download(timeout=300000) as download_info:
        await page.click("#btnDownload")
    download = await download_info.value
    await download.save_as(str(zip_path))
    if not zip_path.exists() or zip_path.stat().st_size < 100:
        raise RuntimeError(f"Download for {year_s} produced empty/missing file")
    if not zipfile.is_zipfile(zip_path):
        raise RuntimeError(f"Download for {year_s} is not a ZIP: {zip_path}")
    print(f"  saved {zip_path.name} ({zip_path.stat().st_size:,} bytes)")
    return zip_path


def extract_and_filter(zip_path: Path, year: int, out_dir: Path) -> pd.DataFrame:
    with zipfile.ZipFile(zip_path) as zf:
        csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise RuntimeError(f"No CSV inside {zip_path.name}")
        with zf.open(csv_names[0]) as fh:
            df = pd.read_csv(fh)

    # Normalize column names
    df.columns = [c.strip().upper() for c in df.columns]
    required = set(FIELDS)
    missing = required - set(df.columns)
    if missing:
        raise RuntimeError(f"Year {year} CSV missing columns: {sorted(missing)}")

    before = len(df)
    df = df[df["UNIQUE_CARRIER"].isin(MAJORS)].copy()
    print(f"  rows {before:,} -> {len(df):,} after majors filter")

    csv_path = out_dir / f"t100_{year}.csv"
    df.to_csv(csv_path, index=False)
    return df


async def run_download() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if FAILURE_FILE.exists():
        FAILURE_FILE.unlink()

    download_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    years_attempted: list[int] = []
    years_ok: list[int] = []
    errors: list[str] = []
    frames: list[pd.DataFrame] = []

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                accept_downloads=True,
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                ),
                locale="en-US",
            )
            page = await context.new_page()
            page.set_default_timeout(120000)

            # Seed session cookies
            await page.goto(HOMEPAGE, wait_until="domcontentloaded", timeout=90000)
            await page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=90000)
            await page.wait_for_selector("#cboYear", timeout=60000)
            available = await page.eval_on_selector(
                "#cboYear",
                "el => Array.from(el.options).map(o => o.value)",
            )
            available_years = {int(y) for y in available if str(y).isdigit()}
            print(f"Years available on form: {sorted(available_years)}")

            target_years = [
                y
                for y in range(YEAR_START, YEAR_END_TRY + 1)
                if y in available_years
            ]
            if not target_years:
                raise RuntimeError(
                    f"No target years in {YEAR_START}..{YEAR_END_TRY} on form; "
                    f"available={sorted(available_years)}"
                )
            print(f"Downloading years: {target_years}")

            for year in target_years:
                years_attempted.append(year)
                try:
                    zip_path = await download_year(page, year, RAW_DIR)
                    df = extract_and_filter(zip_path, year, RAW_DIR)
                    if df.empty:
                        errors.append(f"{year}: ZIP ok but no majors rows")
                        continue
                    frames.append(df)
                    years_ok.append(year)
                except Exception as exc:  # noqa: BLE001 - collect per-year errors
                    msg = f"{year}: {type(exc).__name__}: {exc}"
                    print(f"  ERROR {msg}")
                    errors.append(msg)

            await browser.close()

        if not frames:
            raise RuntimeError(
                "No usable year downloads.\n" + "\n".join(errors) if errors else "No years succeeded"
            )

        combined = pd.concat(frames, ignore_index=True)
        # Keep only expected columns, stable order
        combined = combined[FIELDS]
        COMBINED_CSV.parent.mkdir(parents=True, exist_ok=True)
        combined.to_csv(COMBINED_CSV, index=False)

        meta = {
            "source_url": SOURCE_URL,
            "table": "T-100 Domestic Segment (U.S. Carriers)",
            "download_date": download_date,
            "years_attempted": years_attempted,
            "years_ok": years_ok,
            "errors": errors,
            "majors_carriers": sorted(MAJORS),
            "fields": FIELDS,
            "row_count": int(len(combined)),
            "combined_csv": str(COMBINED_CSV.relative_to(ROOT)),
            "raw_dir": str(RAW_DIR.relative_to(ROOT)),
        }
        META_JSON.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        print(f"\nSUCCESS: {len(years_ok)} years, {len(combined):,} filtered rows")
        print(f"Combined: {COMBINED_CSV}")
        print(f"Meta: {META_JSON}")
        if errors:
            print("Partial errors:")
            for e in errors:
                print(f"  - {e}")
        return 0

    except Exception as exc:  # noqa: BLE001
        write_failure(f"{type(exc).__name__}: {exc}\nYears ok: {years_ok}\nErrors:\n" + "\n".join(errors))
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    return asyncio.run(run_download())


if __name__ == "__main__":
    raise SystemExit(main())
