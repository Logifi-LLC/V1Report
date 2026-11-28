"""
Monthly AI-draft helper for Majors Part B hiring-pace inputs.

Does NOT invent numbers and does NOT scrape Vectors To Hired, FAPA, SkyWest,
or Airbus. Loads the last approved majors_hiring_pace.json, optionally merges
an operator-supplied draft JSON, and writes a draft payload for Derek's
approval email. Missing carriers are carried forward with a loud flag.
"""
from __future__ import annotations

import argparse
import json
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from hiring_pace import (
    DEFAULT_PACE_PATH,
    VALID_SOURCE_TYPES,
    score_hiring_pace_from_payload,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DRAFT_OUT = REPO_ROOT / 'data' / 'draft_hiring_pace.json'

BARRED_HOST_SNIPPETS = (
    'vectorstohired',
    'fapa.aero',
    'skywest',
    'airbus.com',
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _host_barred(url: str) -> bool:
    low = (url or '').lower()
    return any(s in low for s in BARRED_HOST_SNIPPETS)


def merge_draft(
    approved: dict,
    proposed: Optional[dict] = None,
    year: Optional[int] = None,
) -> dict:
    """
    Build a draft hiring-pace payload.

    proposed may contain carrier updates. Any carrier without a usable new
    sourced figure is carried forward from approved with carried_forward=true
    and a loud flag. Forum sources and barred hosts are rejected.
    """
    y = int(year or (proposed or {}).get('year') or approved.get('year') or date.today().year)
    by_code = {
        (c.get('carrier') or c.get('code') or '').upper(): deepcopy(c)
        for c in (approved.get('carriers') or [])
    }
    flags: List[str] = []
    proposed_by = {}
    for c in (proposed or {}).get('carriers') or []:
        code = (c.get('carrier') or c.get('code') or '').upper()
        if code:
            proposed_by[code] = c

    out_carriers: List[Dict[str, Any]] = []
    for code in ('DL', 'UA', 'AA'):
        prev = by_code.get(code)
        prop = proposed_by.get(code)

        if prop is None:
            if prev is None:
                flags.append(f'LOUD: {code} missing and no prior value to carry forward')
                continue
            carried = deepcopy(prev)
            carried['carried_forward'] = True
            carried['carrier'] = code
            flags.append(
                f'LOUD: {code} carried forward '
                f"(last as_of {prev.get('as_of')}, hires {prev.get('ytd_hires')}); "
                'no newer sourced figure in this draft'
            )
            out_carriers.append(carried)
            continue

        source_type = (prop.get('source_type') or '').lower()
        source_url = prop.get('source_url') or ''
        if source_type == 'forum' or source_type not in VALID_SOURCE_TYPES - {'forum'}:
            flags.append(
                f'LOUD: {code} proposed source_type={source_type!r} rejected; '
                'carrying forward prior value'
            )
            if prev:
                carried = deepcopy(prev)
                carried['carried_forward'] = True
                carried['carrier'] = code
                out_carriers.append(carried)
            continue
        if _host_barred(source_url):
            flags.append(
                f'LOUD: {code} proposed URL is barred (VTH/FAPA/SkyWest/Airbus); '
                'carrying forward prior value'
            )
            if prev:
                carried = deepcopy(prev)
                carried['carried_forward'] = True
                carried['carrier'] = code
                out_carriers.append(carried)
            continue
        if prop.get('ytd_hires') is None or not prop.get('as_of'):
            flags.append(
                f'LOUD: {code} proposed update missing ytd_hires/as_of; carrying forward'
            )
            if prev:
                carried = deepcopy(prev)
                carried['carried_forward'] = True
                carried['carrier'] = code
                out_carriers.append(carried)
            continue

        row = {
            'carrier': code,
            'name': prop.get('name') or (prev or {}).get('name') or code,
            'ytd_hires': float(prop['ytd_hires']),
            'as_of': str(prop['as_of'])[:10],
            'source_url': source_url,
            'source_type': source_type,
            'carried_forward': False,
            'notes': prop.get('notes') or '',
        }
        out_carriers.append(row)

    draft = {
        'year': y,
        'status': 'ai_draft',
        'updated_at': date.today().isoformat(),
        'drafted_at': _now_iso(),
        'notes': (
            'AI-DRAFTED hiring-pace inputs for Derek approval. '
            'Do not publish until approved. Never invent numbers.'
        ),
        'flags': flags,
        'carriers': out_carriers,
    }
    return draft


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--approved',
        type=Path,
        default=DEFAULT_PACE_PATH,
        help='Last approved majors_hiring_pace.json',
    )
    parser.add_argument(
        '--proposed',
        type=Path,
        default=None,
        help='Optional operator/AI proposed updates JSON (same schema)',
    )
    parser.add_argument(
        '--out',
        type=Path,
        default=DEFAULT_DRAFT_OUT,
        help='Draft output path',
    )
    parser.add_argument('--year', type=int, default=None)
    args = parser.parse_args()

    approved = json.loads(args.approved.read_text())
    proposed = json.loads(args.proposed.read_text()) if args.proposed else None
    draft = merge_draft(approved, proposed=proposed, year=args.year)
    scored = score_hiring_pace_from_payload(draft)
    draft['preview_score'] = scored

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(draft, indent=2) + '\n')
    print(f'Wrote draft {args.out}')
    print(f'  Preview Part B score: {scored.get("score")}')
    print(f'  Annualized hires: {scored.get("annualized_hires")}')
    if scored.get('flags'):
        print('  FLAGS:')
        for f in scored['flags']:
            print(f'    - {f}')


if __name__ == '__main__':
    main()
