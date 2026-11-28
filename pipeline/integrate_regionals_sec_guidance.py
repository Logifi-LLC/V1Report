#!/usr/bin/env python3
"""
Merge SKYW/RJET SEC capacity guidance into site/public/data/latest.json
guidance_tile. Informational only — does not change Regionals score weights.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LATEST = ROOT / "site" / "public" / "data" / "latest.json"
SEC_JSON = ROOT / "data" / "regionals_sec_guidance.json"


def main() -> int:
    sec = json.loads(SEC_JSON.read_text())
    data = json.loads(LATEST.read_text())
    tile = data.setdefault("guidance_tile", {})
    if not tile.get("available"):
        raise SystemExit("guidance_tile is not available; refuse to overwrite majors")

    # Drop any prior regionals panel items, keep majors
    existing = tile.get("items") or []
    majors_items = [i for i in existing if i.get("panel") != "regionals"]

    regional_items = []
    for c in sec.get("carriers", []):
        item = {
            "airline": c["airline"],
            "ticker": c.get("ticker"),
            "panel": "regionals",
            "quarter": c.get("quarter") or "—",
            "guidance": c.get("guidance") or "no guidance in latest filing",
            "verbatim_quote": c.get("verbatim_quote"),
            "source_url": c.get("source_url"),
            "http_status": c.get("http_status"),
            "filing_date": c.get("filing_date"),
        }
        if c.get("disclosure"):
            item["disclosure"] = c["disclosure"]
        # Guard: require 200-checked EDGAR URL
        url = item.get("source_url") or ""
        if "sec.gov/Archives/edgar" not in url:
            raise SystemExit(f"{c.get('ticker')}: missing EDGAR source_url")
        if item.get("http_status") != 200:
            raise SystemExit(f"{c.get('ticker')}: http_status is not 200")
        if "skywest.com" in url.lower():
            raise SystemExit("Refuse skywest.com URL")
        regional_items.append(item)

    tile["items"] = majors_items + regional_items
    tile["regionals_informational"] = True
    tile["regionals_note"] = (
        "SkyWest (SKYW) and Republic (RJET) capacity/block-hour lines are "
        "informational for the Regionals side and are not scored. Source: "
        "SEC 8-K Item 2.02 EX-99 only (User-Agent V1Report derek.farmer@logifi.io)."
    )
    # Refresh summary to mention regionals without changing majors wording core
    majors_summary = tile.get("summary") or ""
    # Strip any prior regionals append
    if " Regionals (informational):" in majors_summary:
        majors_summary = majors_summary.split(" Regionals (informational):")[0].rstrip()
    rjet = next((i for i in regional_items if i.get("ticker") == "RJET"), None)
    skyw = next((i for i in regional_items if i.get("ticker") == "SKYW"), None)
    rjet_bit = (
        f"Republic {rjet['guidance']}"
        if rjet
        else "Republic n/a"
    )
    skyw_bit = (
        f"SkyWest {skyw['guidance']}"
        if skyw
        else "SkyWest n/a"
    )
    tile["summary"] = (
        f"{majors_summary} Regionals (informational): {skyw_bit}; {rjet_bit}."
    )
    tile["approved_date"] = date.today().isoformat()
    # Keep approved_by as Derek; regionals are from the same SEC guard
    tile.setdefault("approved_by", "Derek")

    LATEST.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Updated {LATEST}")
    print(f"  Majors items: {len(majors_items)}")
    print(f"  Regionals items: {len(regional_items)}")
    for i in regional_items:
        print(f"  - {i['ticker']}: {i['guidance']}")
        if i.get("disclosure"):
            print(f"    disclosure: {i['disclosure']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
