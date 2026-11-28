#!/usr/bin/env python3
"""
Stub: monthly V1 Report update email to confirmed subscribers.

DO NOT wire this into production cron until Derek reviews the draft body
and Resend Audience/Segment setup. This PR must not send to real
subscribers.

Intended flow (later):
1. After gauges publish, load confirmed contacts from Resend
   (Audience/Segment id = RESEND_AUDIENCE_ID, unsubscribed=false).
2. Build a short plain-text + HTML body with Majors/Regionals scores,
   data-as-of dates, and a link to https://v1report.com.
3. Include one-click List-Unsubscribe headers pointing at
   /api/unsubscribe?token=... (HMAC signed, same as confirmation mail).
4. Send via Resend Broadcast or batched Emails.send from V1_FROM_EMAIL.
5. Cadence: one email per month when gauges update. No other marketing.

Usage (dry-run only for now):

  python3 pipeline/send_monthly_update.py
  python3 pipeline/send_monthly_update.py --latest site/public/data/latest.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def build_preview(latest: dict) -> str:
    majors = latest.get("majors", {})
    regionals = latest.get("regionals", {})
    lines = [
        "V1 Report monthly update (STUB - not sent)",
        "=" * 48,
        f"Majors: {majors.get('score')} ({majors.get('zone')})",
        f"Regionals: {regionals.get('score')} ({regionals.get('zone')})",
        f"BTS as of: {latest.get('bts_as_of')}",
        f"FRED as of: {latest.get('fred_as_of')}",
        f"Regionals fetched: {latest.get('regionals_fetched_at')}",
        "",
        "Full reading: https://v1report.com",
        "",
        "Env required later: RESEND_API_KEY, RESEND_AUDIENCE_ID, V1_FROM_EMAIL,",
        "SUBSCRIBE_TOKEN_SECRET (or APPROVAL_SECRET).",
        "This stub never calls Resend.",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Stub monthly subscriber email")
    parser.add_argument(
        "--latest",
        default="site/public/data/latest.json",
        help="Path to published latest.json",
    )
    args = parser.parse_args()

    path = Path(args.latest)
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        return 1

    latest = json.loads(path.read_text())
    print(build_preview(latest))

    if os.environ.get("RESEND_API_KEY"):
        print(
            "\nNote: RESEND_API_KEY is set, but this stub still does not send.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
