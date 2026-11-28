"""
Compare a freshly scored draft against the last published latest.json.

A run is "materially changed" (needs Derek approval email) when any of:
  - Majors or Regionals gauge score changes
  - BTS or FRED as-of month advances / changes
  - Hiring-pace YTD hire counts change
  - Regional bonus, minimums, or class dates change

Timestamps (generated_at, checked_as_of, fetched_at) are ignored.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class ChangeReport:
    changed: bool
    reasons: list[str] = field(default_factory=list)

    def summary(self) -> str:
        if not self.changed:
            return "No material changes vs last published reading."
        return "Material changes:\n" + "\n".join(f"  - {r}" for r in self.reasons)


def _num(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return round(float(value), 4)
    except (TypeError, ValueError):
        return None


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        import json
        return json.dumps(value, sort_keys=True, default=str)
    return str(value).strip()


def _hiring_hires(data: dict) -> dict[str, Optional[float]]:
    hiring = (data.get("majors") or {}).get("hiring_pace") or {}
    out: dict[str, Optional[float]] = {}
    for row in hiring.get("carriers") or []:
        code = str(row.get("carrier") or "").upper()
        if not code:
            continue
        out[code] = _num(row.get("ytd_hires"))
    return out


def _regional_facts(data: dict) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for row in data.get("regional_carriers") or []:
        code = str(row.get("code") or "").upper()
        if not code:
            continue
        class_dates = row.get("class_dates") or []
        if isinstance(class_dates, list):
            dates = sorted(str(d) for d in class_dates)
        else:
            dates = [str(class_dates)]
        out[code] = {
            "bonus": _num(row.get("bonus")),
            "dec_captain_bonus": _num(row.get("dec_captain_bonus")),
            "bonus_type": _norm_text(row.get("bonus_type")),
            "minimums_text": _norm_text(row.get("minimums_text")),
            "minimums": _norm_text(row.get("minimums") or {}),
            "class_dates": dates,
        }
    return out


def detect_changes(published: dict, draft: dict) -> ChangeReport:
    """Return whether draft differs materially from published."""
    reasons: list[str] = []

    pub_maj = _num((published.get("majors") or {}).get("score"))
    draft_maj = _num((draft.get("majors") or {}).get("score"))
    if pub_maj != draft_maj:
        reasons.append(f"Majors score {pub_maj} -> {draft_maj}")

    pub_reg = _num((published.get("regionals") or {}).get("score"))
    draft_reg = _num((draft.get("regionals") or {}).get("score"))
    if pub_reg != draft_reg:
        reasons.append(f"Regionals score {pub_reg} -> {draft_reg}")

    pub_bts = _norm_text(published.get("bts_as_of"))
    draft_bts = _norm_text(draft.get("bts_as_of"))
    if pub_bts != draft_bts:
        reasons.append(f"BTS month {pub_bts or '(none)'} -> {draft_bts or '(none)'}")

    pub_fred = _norm_text(published.get("fred_as_of"))
    draft_fred = _norm_text(draft.get("fred_as_of"))
    if pub_fred != draft_fred:
        reasons.append(f"FRED month {pub_fred or '(none)'} -> {draft_fred or '(none)'}")

    pub_hires = _hiring_hires(published)
    draft_hires = _hiring_hires(draft)
    for code in sorted(set(pub_hires) | set(draft_hires)):
        if pub_hires.get(code) != draft_hires.get(code):
            reasons.append(
                f"Hiring pace {code} YTD hires "
                f"{pub_hires.get(code)} -> {draft_hires.get(code)}"
            )

    pub_facts = _regional_facts(published)
    draft_facts = _regional_facts(draft)
    for code in sorted(set(pub_facts) | set(draft_facts)):
        before = pub_facts.get(code)
        after = draft_facts.get(code)
        if before is None and after is not None:
            reasons.append(f"Regional {code} added to table")
            continue
        if after is None and before is not None:
            reasons.append(f"Regional {code} removed from table")
            continue
        if before == after:
            continue
        assert before is not None and after is not None
        if before["bonus"] != after["bonus"] or before["dec_captain_bonus"] != after["dec_captain_bonus"] or before["bonus_type"] != after["bonus_type"]:
            reasons.append(
                f"Regional {code} bonus {before['bonus']} -> {after['bonus']}"
            )
        if before["minimums_text"] != after["minimums_text"] or before["minimums"] != after["minimums"]:
            reasons.append(f"Regional {code} minimums changed")
        if before["class_dates"] != after["class_dates"]:
            reasons.append(f"Regional {code} class dates changed")

    return ChangeReport(changed=bool(reasons), reasons=reasons)


def detect_changes_from_paths(published_path, draft_path) -> ChangeReport:
    import json
    from pathlib import Path

    published = json.loads(Path(published_path).read_text())
    draft = json.loads(Path(draft_path).read_text())
    return detect_changes(published, draft)


if __name__ == "__main__":
    import argparse
    import json
    import sys
    from pathlib import Path

    parser = argparse.ArgumentParser(description="Detect material draft changes")
    parser.add_argument("--published", required=True)
    parser.add_argument("--draft", required=True)
    parser.add_argument(
        "--write-json",
        help="Optional path to write {changed, reasons} JSON",
    )
    args = parser.parse_args()

    report = detect_changes_from_paths(args.published, args.draft)
    print(report.summary())
    if args.write_json:
        Path(args.write_json).write_text(
            json.dumps({"changed": report.changed, "reasons": report.reasons}, indent=2)
        )
    sys.exit(0)
