"""
Loud source-break alert email. Always sent when source-watch detects a failure.
Independent of the weekly draft change-detection gate.
"""
from __future__ import annotations

import os
from datetime import datetime


def build_alert_body(statuses: dict[str, str]) -> tuple[str, str]:
    lines = [
        "V1 Report SOURCE BREAK",
        "=" * 50,
        "",
        f"Checked: {datetime.now().isoformat()}",
        "",
        "One or more pipeline sources failed the weekly health check.",
        "This alert always emails, even when gauge readings did not change.",
        "",
        "STATUS",
        "-" * 50,
    ]
    for name, status in statuses.items():
        mark = "FAILED" if status == "failed" else status.upper()
        lines.append(f"  {name}: {mark}")
    lines.extend(
        [
            "",
            "Check the Source Health Check workflow logs and artifacts.",
            "https://github.com/Logifi-LLC/V1Report/actions/workflows/source-watch.yml",
            "",
            "---",
            "V1 Report Pipeline",
        ]
    )
    text = "\n".join(lines)
    rows = "".join(
        f"<tr><td style='padding:8px;border:1px solid #ddd'>{n}</td>"
        f"<td style='padding:8px;border:1px solid #ddd'>{s}</td></tr>"
        for n, s in statuses.items()
    )
    html = f"""
    <html><body style="font-family: monospace; max-width: 720px;">
      <h1 style="color:#991b1b;">V1 Report SOURCE BREAK</h1>
      <p>Checked: {datetime.now().isoformat()}</p>
      <p>This alert always emails, even when gauge readings did not change.</p>
      <table style="border-collapse:collapse;width:100%;">
        <tr style="background:#fee2e2;"><th style="padding:8px;border:1px solid #ddd;">Source</th>
        <th style="padding:8px;border:1px solid #ddd;">Status</th></tr>
        {rows}
      </table>
      <p><a href="https://github.com/Logifi-LLC/V1Report/actions/workflows/source-watch.yml">Workflow logs</a></p>
    </body></html>
    """
    return text, html


def send_source_alert(statuses: dict[str, str], dry_run: bool = True) -> bool:
    from_email = os.environ.get("V1_FROM_EMAIL", "info@logifi.io")
    to_email = os.environ.get("V1_TO_EMAIL", "derek.farmer@logifi.io")
    resend_api_key = os.environ.get("RESEND_API_KEY")
    subject = "V1 Report SOURCE BREAK - check pipeline"
    text_body, html_body = build_alert_body(statuses)

    if dry_run:
        print("=" * 80)
        print("DRY RUN - Source alert would be sent:")
        print("=" * 80)
        print(f"From: {from_email}")
        print(f"To: {to_email}")
        print(f"Subject: {subject}")
        print(text_body)
        return True

    if not resend_api_key:
        print("ERROR: RESEND_API_KEY not set; refusing silent dry-run fallback")
        print("Set RESEND_API_KEY, or set DRY_RUN=true only on deliberate manual dispatch")
        print(text_body)
        return False

    try:
        import resend

        resend.api_key = resend_api_key
        email = resend.Emails.send(
            {
                "from": from_email,
                "to": [to_email],
                "subject": subject,
                "text": text_body,
                "html": html_body,
            }
        )
        print(f"Source alert sent: {email}")
        return True
    except Exception as exc:
        print(f"Source alert send failed: {exc}")
        return False


if __name__ == "__main__":
    import sys

    statuses = {
        "BTS": os.environ.get("BTS_STATUS", "unknown"),
        "FRED": os.environ.get("FRED_STATUS", "unknown"),
        "Regionals": os.environ.get("REGIONALS_STATUS", "unknown"),
    }
    # Default false: scheduled runs must send or fail, not silently dry-run.
    dry_run = os.environ.get("DRY_RUN", "false").lower() in ("true", "1", "yes")
    ok = send_source_alert(statuses, dry_run=dry_run)
    sys.exit(0 if ok else 1)
