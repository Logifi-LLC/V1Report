"""
Publish a no-change weekly refresh: bump checked_as_of (and generated_at)
on the last published latest.json without altering scores or source months.

Used when the weekly pipeline finds no material changes and skips the
approval email.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def refresh_checked_as_of(
    latest_path: Path,
    when: datetime | None = None,
) -> dict:
    """Update checked_as_of / generated_at on latest.json; return the data."""
    when = when or datetime.now(timezone.utc).replace(tzinfo=None)
    stamp = when.isoformat()

    data = json.loads(latest_path.read_text())
    data["checked_as_of"] = stamp
    data["generated_at"] = stamp
    data["refresh_kind"] = "no_change"
    latest_path.write_text(json.dumps(data, indent=2) + "\n")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="Bump checked_as_of on latest.json")
    parser.add_argument(
        "--latest",
        default="site/public/data/latest.json",
        help="Path to published latest.json",
    )
    args = parser.parse_args()

    path = Path(args.latest)
    if not path.exists():
        raise SystemExit(f"Missing {path}")

    data = refresh_checked_as_of(path)
    print(f"Refreshed checked_as_of={data['checked_as_of']} on {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
