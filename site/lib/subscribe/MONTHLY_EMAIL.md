# Monthly subscriber email (stub)

Cadence: one email per month when the gauges update.

This PR ships signup, double opt-in, and unsubscribe only. Do not send
broadcasts to the audience until Derek reviews copy and Resend setup.

## Later send path

Use `pipeline/send_monthly_update.py` as the starting point. It currently
prints a dry-run preview from `latest.json` and never calls Resend.

Required env for a real send:

- `RESEND_API_KEY`
- `RESEND_AUDIENCE_ID` (Audience or Segment id for V1 Report subscribers)
- `V1_FROM_EMAIL` (currently `info@logifi.io`)
- `SUBSCRIBE_TOKEN_SECRET` (or existing `APPROVAL_SECRET`) for unsubscribe links

Every message must include one-click `List-Unsubscribe` /
`List-Unsubscribe-Post` pointing at `/api/unsubscribe`.
