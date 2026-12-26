"""
Send weekly draft approval email via Resend.

Only called when detect_changes finds a material change. No-change weekly
runs refresh checked_as_of and skip this email.
"""
import json
import os
import hmac
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Optional


def generate_approval_token(draft_id: str, secret: str) -> str:
    """Generate HMAC-signed approval token."""
    message = f"{draft_id}:{datetime.now().strftime('%Y%m%d')}"
    signature = hmac.new(
        secret.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    return f"{message}:{signature}"


def verify_approval_token(token: str, secret: str) -> bool:
    """Verify approval token signature."""
    try:
        parts = token.rsplit(':', 1)
        if len(parts) != 2:
            return False
        
        message, signature = parts
        expected = hmac.new(
            secret.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(signature, expected)
    except:
        return False


def format_carrier_table(carriers: list) -> str:
    """Format carrier data as text table."""
    lines = []
    lines.append("CARRIER DETAILS")
    lines.append("=" * 80)
    
    for carrier in carriers:
        lines.append(f"\n{carrier['name']} ({carrier['code']})")
        lines.append(f"  Fetched: {carrier['fetched_at']}")
        
        if carrier.get('fetch_error'):
            lines.append(f"  ❌ FETCH FAILED: {carrier['fetch_error']}")
        else:
            if carrier.get('bonus'):
                lines.append(f"  💰 Bonus: ${carrier['bonus']:,.0f}")
                if carrier.get('bonus_context'):
                    lines.append(f"     Context: {carrier['bonus_context'][:100]}...")
            else:
                lines.append(f"  💰 Bonus: None posted")
            
            if carrier.get('minimums_text'):
                lines.append(f"  📋 Minimums: {carrier['minimums_text']}")
            else:
                lines.append(f"  📋 Minimums: Not found")
            
            if carrier.get('class_dates'):
                lines.append(f"  📅 Classes: {', '.join(carrier['class_dates'][:2])}")
            
            if carrier.get('excerpts'):
                lines.append(f"  Excerpts:")
                for exc in carrier['excerpts']:
                    lines.append(f"    • {exc}")
    
    return '\n'.join(lines)


def build_email_body(
    latest_data: dict,
    approval_link: str,
    change_reasons: Optional[list] = None,
) -> tuple[str, str]:
    """Build plain text and HTML email body."""
    
    # Plain text version
    text_lines = [
        "V1 Report Weekly Draft",
        "=" * 50,
        "",
        f"Generated: {latest_data['generated_at']}",
        "",
    ]

    if change_reasons:
        text_lines.extend([
            "WHAT CHANGED (approval required)",
            "-" * 50,
        ])
        for reason in change_reasons:
            text_lines.append(f"  - {reason}")
        text_lines.append("")
        text_lines.append(
            "Note: BTS and FRED release monthly, so the employment trend "
            "normally only moves when a new month lands."
        )
        text_lines.append("")

    text_lines.extend([
        "CURRENT SCORES",
        "-" * 50,
        f"Majors: {latest_data['majors']['score']} ({latest_data['majors']['zone'].upper()})",
        f"  Data: BTS {latest_data['bts_as_of']}, FRED {latest_data['fred_as_of']}",
        f"  Employment trend (50%): {(latest_data['majors'].get('employment_trend') or {}).get('score', latest_data['majors']['components'].get('employment_trend'))}",
        f"  Hiring pace (50%): {(latest_data['majors'].get('hiring_pace') or {}).get('score', latest_data['majors']['components'].get('hiring_pace'))}",
        "",
    ])

    # Part B hiring-pace draft details for Derek to approve/fix
    hiring = latest_data['majors'].get('hiring_pace') or {}
    text_lines.extend([
        "MAJORS HIRING PACE (Part B) - AI-DRAFTED / APPROVE OR FIX",
        "-" * 50,
        f"  Annualized Big-3 hires: {hiring.get('annualized_hires')}",
        f"  As of: {hiring.get('as_of')}",
        f"  Status: {hiring.get('status', 'unknown')}",
    ])
    for flag in hiring.get('flags') or []:
        text_lines.append(f"  FLAG: {flag}")
    for row in hiring.get('carriers') or []:
        carried = ' CARRIED-FORWARD' if row.get('carried_forward') else ''
        text_lines.append(
            f"  {row.get('carrier')}: {row.get('ytd_hires')} YTD as of {row.get('as_of')} "
            f"[{row.get('source_type')}]{carried}"
        )
        text_lines.append(f"    Source: {row.get('source_url')}")
    text_lines.append("")

    # Also surface standalone draft file if present
    draft_path = Path(__file__).parent.parent / 'data' / 'draft_hiring_pace.json'
    if draft_path.exists():
        try:
            draft = json.loads(draft_path.read_text())
            text_lines.extend([
                "DRAFT HIRING PACE FILE (data/draft_hiring_pace.json)",
                "-" * 50,
                f"  Draft status: {draft.get('status')}",
                f"  Preview Part B: {(draft.get('preview_score') or {}).get('score')}",
            ])
            for flag in draft.get('flags') or []:
                text_lines.append(f"  FLAG: {flag}")
            text_lines.append("")
        except Exception:
            pass
    
    # Regionals
    regionals = latest_data.get('regionals') or {}
    n_with_bonus = regionals.get('n_carriers_with_bonus')
    n_total = regionals.get('n_carriers_total') or regionals.get('n_carriers')
    if n_total is None:
        n_total = len(latest_data.get('regional_carriers') or [])
    if regionals.get('insufficient_data'):
        text_lines.extend([
            f"Regionals: INSUFFICIENT DATA",
            f"  Reason: {regionals.get('reason', 'Unknown')}",
            f"  Carriers with bonus: {n_with_bonus or 0}/{n_total or 0}",
        ])
    else:
        text_lines.extend([
            f"Regionals: {regionals.get('score')} ({str(regionals.get('zone', '')).upper()})",
            f"  Bonus index: ${regionals.get('bonus_index_k')}k",
            f"  Carriers posting: {n_with_bonus}/{n_total}",
        ])
        if regionals.get('minimums_score'):
            text_lines.append(
                f"  Minimums score: {regionals['minimums_score']} "
                f"(weight {regionals.get('minimums_weight', 0)*100:.0f}%)"
            )
    
    text_lines.extend([
        "",
        format_carrier_table(latest_data.get('regional_carriers') or []),
        "",
        "INDUSTRY GUIDANCE (SAMPLE - for approval)",
        "-" * 50,
        "NOTE: Sample guidance below. Approve for Derek to research and add real",
        "guidance from airline earnings releases before next publish.",
        ""
    ])
    
    # Show sample guidance in email for Derek to approve
    from fetch_guidance import get_sample_guidance
    sample_guidance = get_sample_guidance()
    
    for item in sample_guidance:
        text_lines.extend([
            f"{item['airline']} ({item['quarter']}) [SAMPLE]",
            f"  {item['guidance']}",
            f"  Source: {item['source_url']}",
            f"  Date: {item['date']}",
            ""
        ])
    
    text_lines.extend([
        "",
        "",
        "=" * 80,
        "",
        "ACTIONS",
        "",
        "✅ APPROVE & PUBLISH:",
        approval_link,
        "",
        "❌ REJECT / REQUEST CHANGES:",
        "Reply to this email with your requested changes.",
        "",
        "This approval link expires in 7 days.",
        "",
        "---",
        "V1 Report Pipeline",
        "https://github.com/Logifi-LLC/V1Report"
    ])
    
    text_body = '\n'.join(text_lines)
    
    change_html = ""
    if change_reasons:
        items = "".join(f"<li>{reason}</li>" for reason in change_reasons)
        change_html = f"""
        <h2>What Changed</h2>
        <ul>{items}</ul>
        <p style="font-size: 13px; color: #4b5563;">
          BTS and FRED release monthly, so the employment trend normally only
          moves when a new month lands.
        </p>
        """

    # HTML version (simple)
    html_body = f"""
    <html>
    <body style="font-family: monospace; max-width: 800px; margin: 0 auto; padding: 20px;">
        <h1>V1 Report Weekly Draft</h1>
        <p><strong>Generated:</strong> {latest_data['generated_at']}</p>
        {change_html}
        
        <h2>Current Scores</h2>
        <table style="border-collapse: collapse; width: 100%; margin-bottom: 20px;">
            <tr style="background: #f3f4f6;">
                <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Gauge</th>
                <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Score</th>
                <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Zone</th>
                <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">Data As Of</th>
            </tr>
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">Majors</td>
                <td style="padding: 8px; border: 1px solid #ddd; font-weight: bold;">{latest_data['majors']['score']}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">{latest_data['majors']['zone'].upper()}</td>
                <td style="padding: 8px; border: 1px solid #ddd;">BTS {latest_data['bts_as_of']}, FRED {latest_data['fred_as_of']}</td>
            </tr>
            <tr>
                <td style="padding: 8px; border: 1px solid #ddd;">Regionals</td>
                <td style="padding: 8px; border: 1px solid #ddd; font-weight: bold;">
                    {'INSUFFICIENT DATA' if latest_data['regionals'].get('insufficient_data') else latest_data['regionals']['score']}
                </td>
                <td style="padding: 8px; border: 1px solid #ddd;">
                    {latest_data['regionals'].get('reason', latest_data['regionals']['zone'].upper()) if latest_data['regionals'].get('insufficient_data') else latest_data['regionals']['zone'].upper()}
                </td>
                <td style="padding: 8px; border: 1px solid #ddd;">{latest_data['regionals_fetched_at'][:10]}</td>
            </tr>
        </table>
        
        <h2>Regional Carriers</h2>
        <pre style="background: #f9fafb; padding: 15px; border-radius: 5px; overflow-x: auto;">
{format_carrier_table(latest_data['regional_carriers'])}
        </pre>
        
        <div style="background: #dcfce7; border: 2px solid #16a34a; padding: 20px; margin: 30px 0; border-radius: 8px;">
            <h2 style="margin-top: 0; color: #166534;">✅ Approve & Publish</h2>
            <p><a href="{approval_link}" style="color: #166534; font-weight: bold;">Click here to approve and publish this draft</a></p>
            <p style="font-size: 12px; color: #166534;">This link expires in 7 days</p>
        </div>
        
        <div style="background: #fee2e2; border: 2px solid #dc2626; padding: 20px; margin: 30px 0; border-radius: 8px;">
            <h2 style="margin-top: 0; color: #991b1b;">❌ Request Changes</h2>
            <p style="color: #991b1b;">Reply to this email with your requested changes. The draft will not be published until you approve.</p>
        </div>
        
        <hr style="margin: 40px 0;"/>
        <p style="font-size: 12px; color: #6b7280;">
            V1 Report Pipeline<br/>
            <a href="https://github.com/Logifi-LLC/V1Report">GitHub</a>
        </p>
    </body>
    </html>
    """
    
    return text_body, html_body


def send_approval_email(
    latest_json_path: Path,
    dry_run: bool = True,
    change_reasons: Optional[list] = None,
) -> bool:
    """
    Send approval email via Resend.
    
    Args:
        latest_json_path: Path to latest.json
        dry_run: If True, log email instead of sending
        change_reasons: Optional material-change list from detect_changes
    
    Returns:
        True if sent successfully (or dry-run logged)
    """
    # Load data
    latest_data = json.loads(latest_json_path.read_text())

    if change_reasons is None:
        reasons_env = os.environ.get('CHANGE_REASONS_JSON')
        if reasons_env:
            try:
                change_reasons = json.loads(reasons_env)
            except json.JSONDecodeError:
                change_reasons = [reasons_env]
        reasons_file = os.environ.get('CHANGE_REASONS_FILE')
        if reasons_file and Path(reasons_file).exists():
            payload = json.loads(Path(reasons_file).read_text())
            change_reasons = payload.get('reasons') or change_reasons
    
    # Get env vars
    resend_api_key = os.environ.get('RESEND_API_KEY')
    approval_secret = os.environ.get('APPROVAL_SECRET', 'dev-secret-not-secure')
    from_email = os.environ.get('V1_FROM_EMAIL', 'info@logifi.io')
    to_email = os.environ.get('V1_TO_EMAIL', 'derek.farmer@logifi.io')
    base_url = os.environ.get('APPROVAL_BASE_URL', 'https://github.com/Logifi-LLC/V1Report/actions/workflows/publish.yml')
    
    # Generate approval token (weekly draft id = calendar date)
    draft_id = datetime.now().strftime('%Y%m%d')
    approval_token = generate_approval_token(draft_id, approval_secret)
    approval_link = f"{base_url}?approval_token={approval_token}"
    
    # Build email
    subject = f"V1 Report draft - week of {datetime.now().strftime('%b %d, %Y')} - needs your OK"
    text_body, html_body = build_email_body(
        latest_data, approval_link, change_reasons=change_reasons
    )
    
    if dry_run:
        print("=" * 80)
        print("DRY RUN - Email would be sent:")
        print("=" * 80)
        print(f"From: {from_email}")
        print(f"To: {to_email}")
        print(f"Subject: {subject}")
        print("=" * 80)
        print(text_body)
        print("=" * 80)
        return True

    if not resend_api_key:
        print("ERROR: RESEND_API_KEY not set; refusing silent dry-run fallback")
        print("Set RESEND_API_KEY, or set DRY_RUN=true only on deliberate manual dispatch")
        return False
    
    # Send via Resend
    try:
        import resend
        resend.api_key = resend_api_key
        
        params = {
            "from": from_email,
            "to": [to_email],
            "subject": subject,
            "text": text_body,
            "html": html_body
        }
        
        email = resend.Emails.send(params)
        print(f"Email sent: {email}")
        return True
        
    except Exception as e:
        print(f"Email send failed: {e}")
        return False


if __name__ == '__main__':
    import sys
    
    # Check for latest.json
    latest_path = Path(__file__).parent.parent / 'site' / 'public' / 'data' / 'latest.json'
    if not latest_path.exists():
        print(f"ERROR: {latest_path} not found")
        print("Run: python3 pipeline/publish_data.py")
        sys.exit(1)
    
    # DRY_RUN must be explicit. Scheduled weekly runs set DRY_RUN=false.
    dry_run = os.environ.get('DRY_RUN', 'true').lower() in ('true', '1', 'yes')
    
    success = send_approval_email(latest_path, dry_run=dry_run)
    sys.exit(0 if success else 1)
