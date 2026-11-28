#!/usr/bin/env python3
"""
Extract forward capacity / block-hour guidance for publicly traded regionals
from SEC 8-K Item 2.02 earnings releases (EX-99.x only).

Guard (same as majors):
  - Verbatim quote from the filing text
  - Direct EDGAR URL that returns HTTP 200
  - User-Agent: V1Report derek.farmer@logifi.io

Does NOT fetch skywest.com or any recruiting pages.
If no explicit forward capacity/block-hour guidance is found, records
'no guidance in latest filing' with the checked filing URL.
"""
from __future__ import annotations

import json
import re
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

USER_AGENT = "V1Report derek.farmer@logifi.io"
RATE_LIMIT = 0.12
ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "data" / "regionals_sec_guidance.json"

CARRIERS = {
    "SKYW": {
        "name": "SkyWest Inc.",
        "cik": "0000793733",
        "disclosure": None,
    },
    "RJET": {
        "name": "Republic Airways Holdings",
        "cik": "0000810332",
        "disclosure": "Derek Farmer (builder of this meter) flies for Republic Airways.",
    },
}

# Explicit forward capacity / block-hour signals only — not fleet delivery tables,
# not historical quarter results.
CAPACITY_KEYWORDS = (
    "available seat mile",
    "available seat miles",
    " asm",
    "asms",
    "block hour",
    "block hours",
    "capacity",
)
FORWARD_KEYWORDS = (
    "expect",
    "expects",
    "expected",
    "guide",
    "guidance",
    "outlook",
    "forecast",
    "anticipate",
    "anticipates",
    "plan to",
    "plans to",
    "projected",
    "approximately",
    "full year",
    "full-year",
    "fourth quarter",
    "next year",
    "~",
    "no change",
)
FALSE_POSITIVE = (
    "onclick",
    "javascript",
    "href=",
    "shall have the meaning",
    "forward-looking statements",
    "safe harbor",
    "cautionary",
    "risk factor",
    "private securities litigation",
    "actual results to differ",
)
# Past-tense / historical result language — not forward guidance
HISTORICAL_ONLY = (
    "increased",
    "decreased",
    "was also",
    "were ",
    "produced block hours of",
    "compared to q",
    "for the three months ended",
    "for the nine months ended",
    "primarily attributable to the",
)


def sec_get(url: str) -> requests.Response:
    time.sleep(RATE_LIMIT)
    return requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)


def find_latest_earnings_8k(cik: str) -> dict | None:
    """Find most recent 8-K with Item 2.02 (results of operations / earnings)."""
    cik_padded = cik.zfill(10)
    url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"
    resp = sec_get(url)
    resp.raise_for_status()
    data = resp.json()
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accessions = recent.get("accessionNumber", [])
    primary = recent.get("primaryDocument", [])
    items_list = recent.get("items", [])

    candidates = []
    for i, form in enumerate(forms):
        if form not in ("8-K", "8-K/A"):
            continue
        items = items_list[i] if i < len(items_list) else ""
        score = 10 if "2.02" in str(items) else 0
        candidates.append(
            {
                "form": form,
                "filing_date": dates[i],
                "accession": accessions[i],
                "primary_document": primary[i] if i < len(primary) else None,
                "items": items,
                "score": score,
            }
        )

    if not candidates:
        return None

    candidates.sort(key=lambda c: (c["score"], c["filing_date"]), reverse=True)
    top_score = candidates[0]["score"]
    top = [c for c in candidates if c["score"] == top_score]
    top.sort(key=lambda c: c["filing_date"], reverse=True)
    best = top[0]
    if best["score"] == 0:
        best = sorted(candidates, key=lambda c: c["filing_date"], reverse=True)[0]

    return {
        "cik": str(int(cik)),
        "cik_padded": cik.zfill(10),
        "accession": best["accession"],
        "filing_date": best["filing_date"],
        "form": best["form"],
        "items": best["items"],
        "primary_document": best["primary_document"],
    }


def list_ex99_docs(cik: str, accession: str) -> list[dict]:
    """
    Resolve EX-99.x exhibit filenames.

    Filenames often omit 'ex99' (e.g. republicairwaysholdingsinc.htm),
    so parse the complete submission text for <TYPE>EX-99.* + <FILENAME>.
    Fall back to index.json name heuristics.
    """
    accession_folder = accession.replace("-", "")
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_folder}"
    docs: list[dict] = []
    seen: set[str] = set()

    # Preferred: complete submission text maps TYPE -> FILENAME
    txt_url = f"{base}/{accession}.txt"
    resp = sec_get(txt_url)
    if resp.status_code == 200 and resp.text:
        # SEC submission segments: <TYPE>EX-99.1 ... <FILENAME>foo.htm
        for m in re.finditer(
            r"<TYPE>\s*(EX-99[^\s<]*)\s*.*?<FILENAME>\s*([^\s<]+)",
            resp.text,
            re.I | re.S,
        ):
            ex_type = m.group(1).strip()
            name = m.group(2).strip()
            if not name.lower().endswith((".htm", ".html", ".txt")):
                continue
            if name in seen:
                continue
            seen.add(name)
            docs.append(
                {
                    "name": name,
                    "type": ex_type.upper(),
                    "url": f"{base}/{name}",
                }
            )

    if docs:
        return docs

    # Fallback: index.json filename heuristics
    index_url = f"{base}/index.json"
    resp = sec_get(index_url)
    resp.raise_for_status()
    items = resp.json().get("directory", {}).get("item", [])
    for item in items:
        name = item.get("name") or ""
        lower = name.lower()
        if "ex" in lower and "99" in lower and lower.endswith((".htm", ".html", ".txt")):
            if name in seen:
                continue
            seen.add(name)
            docs.append({"name": name, "type": "EX-99?", "url": f"{base}/{name}"})
    return docs


def fetch_200(url: str) -> tuple[str | None, int]:
    resp = sec_get(url)
    if resp.status_code == 200 and resp.text:
        return resp.text, 200
    return None, resp.status_code


def _looks_historical_only(lower: str) -> bool:
    """Reject past-quarter results that are not forward guidance."""
    if any(h in lower for h in HISTORICAL_ONLY):
        # Allow if it also has clear forward guidance framing
        if not any(
            f in lower
            for f in (
                "guidance",
                "outlook",
                "full year",
                "full-year",
                "fourth quarter",
                "expect",
                "forecast",
                "~",
            )
        ):
            return True
    return False


def extract_capacity_quotes(html: str) -> list[str]:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    text = re.sub(r"\s+", " ", text)

    quotes: list[str] = []

    # Table-style guidance: "Block hour production ~ 880,000"
    # Require at least one digit so "production," does not match via [\d,]+
    for m in re.finditer(
        r"(Block hours? production\s*[~≈]?\s*\d[\d,]*(?:\s*(?:No change|unchanged))?)",
        text,
        re.I,
    ):
        q = " ".join(m.group(1).split())
        quotes.append(q)

    # Also: "expects ... block hours ..." sentence form
    sentences = re.split(r"(?<=[.!?])\s+", text)
    for sent in sentences:
        sent_clean = " ".join(sent.strip().split())
        if len(sent_clean) < 40 or len(sent_clean) > 500:
            continue
        lower = sent_clean.lower()
        if any(bad in lower for bad in FALSE_POSITIVE):
            continue
        if not any(k in lower for k in CAPACITY_KEYWORDS):
            continue
        if not any(k in lower for k in FORWARD_KEYWORDS):
            continue
        if _looks_historical_only(lower):
            continue
        # Require a number or ~ / percent / directional guidance word
        if not re.search(
            r"(\d|%|percent|flat|grow|growth|increase|decrease|reduce|~|approximately|no change)",
            lower,
        ):
            continue
        quotes.append(sent_clean)

    # de-dupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for q in quotes:
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(q)
    return out


def summarize_guidance(quotes: list[str]) -> str:
    if not quotes:
        return "no guidance in latest filing"
    for q in quotes:
        lower = q.lower()
        if "block hour" in lower:
            m = re.search(
                r"block hours? production\s*([~≈]?\s*\d[\d,]*)(?:\s*(no change|unchanged))?",
                q,
                re.I,
            )
            if m:
                num = m.group(1).strip()
                suffix = f" ({m.group(2)})" if m.group(2) else ""
                return f"Full year 2026 block hour production {num}{suffix}"
            return q[:180].strip()
        if "capacity" in lower or "asm" in lower:
            return q[:180].strip()
    return quotes[0][:180]


def filing_quarter_label(filing_date: str) -> str:
    year, month, _ = filing_date.split("-")
    month_i = int(month)
    if month_i in (1, 2, 3):
        return f"Q4 {int(year) - 1}"
    if month_i in (4, 5, 6):
        return f"Q1 {year}"
    if month_i in (7, 8, 9):
        return f"Q2 {year}"
    return f"Q3 {year}"


def process_carrier(ticker: str, info: dict) -> dict:
    print(f"\n{info['name']} ({ticker})")
    filing = find_latest_earnings_8k(info["cik"])
    if not filing:
        return {
            "ticker": ticker,
            "airline": info["name"],
            "panel": "regionals",
            "guidance": "no guidance in latest filing",
            "verbatim_quote": None,
            "source_url": None,
            "http_status": None,
            "filing_date": None,
            "quarter": None,
            "disclosure": info.get("disclosure"),
            "notes": "No 8-K found",
        }

    print(
        f"  Filing: {filing['form']} {filing['filing_date']} "
        f"{filing['accession']} items={filing['items']}"
    )
    docs = list_ex99_docs(filing["cik"], filing["accession"])
    print(f"  EX-99 docs: {[(d['name'], d.get('type')) for d in docs]}")

    chosen_url = None
    chosen_status = None
    quotes: list[str] = []
    checked: list[dict] = []

    for doc in docs:
        text, status = fetch_200(doc["url"])
        checked.append(
            {"url": doc["url"], "status": status, "name": doc["name"], "type": doc.get("type")}
        )
        print(f"  {doc['name']} ({doc.get('type')}): HTTP {status}")
        if status != 200 or not text:
            continue
        found = extract_capacity_quotes(text)
        if found and (chosen_url is None or len(found) > len(quotes)):
            chosen_url = doc["url"]
            chosen_status = status
            quotes = found

    # Always keep a 200-checked EX-99 URL even when no forward guidance
    if chosen_url is None:
        for c in checked:
            if c["status"] == 200:
                chosen_url = c["url"]
                chosen_status = 200
                break

    guidance = summarize_guidance(quotes)
    verbatim = quotes[0] if quotes else None
    filing_date = filing["filing_date"]

    result = {
        "ticker": ticker,
        "airline": info["name"],
        "panel": "regionals",
        "guidance": guidance,
        "verbatim_quote": verbatim,
        "all_quotes": quotes[:5],
        "source_url": chosen_url,
        "http_status": chosen_status,
        "filing_date": filing_date,
        "accession": filing["accession"],
        "form": filing["form"],
        "items": filing["items"],
        "quarter": filing_quarter_label(filing_date),
        "disclosure": info.get("disclosure"),
        "checked_documents": checked,
        "notes": None
        if quotes
        else "No explicit forward capacity/block-hour guidance in EX-99 exhibits",
    }
    print(f"  Guidance: {guidance}")
    if verbatim:
        print(f"  Quote: {verbatim[:200]}")
    return result


def main() -> int:
    print("Regionals SEC capacity guidance (8-K EX-99)")
    print("=" * 72)
    results = []
    for ticker, info in CARRIERS.items():
        try:
            results.append(process_carrier(ticker, info))
        except Exception as e:
            print(f"  ERROR: {e}")
            results.append(
                {
                    "ticker": ticker,
                    "airline": info["name"],
                    "panel": "regionals",
                    "guidance": "no guidance in latest filing",
                    "verbatim_quote": None,
                    "source_url": None,
                    "http_status": None,
                    "disclosure": info.get("disclosure"),
                    "error": str(e),
                }
            )

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "user_agent": USER_AGENT,
        "source": "SEC EDGAR 8-K Item 2.02 / EX-99 exhibits only",
        "carriers": results,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")
    print(f"\nWrote {OUT_JSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
