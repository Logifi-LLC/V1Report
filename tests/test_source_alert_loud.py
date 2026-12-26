"""Source alerts must not silently dry-run when RESEND_API_KEY is missing."""
from __future__ import annotations

import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent / "pipeline"
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))

from send_source_alert import send_source_alert  # noqa: E402


def test_missing_resend_key_fails_when_not_dry_run(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    ok = send_source_alert({"BTS": "failed", "FRED": "ok"}, dry_run=False)
    assert ok is False


def test_explicit_dry_run_ok_without_key(monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    ok = send_source_alert({"BTS": "failed"}, dry_run=True)
    assert ok is True
