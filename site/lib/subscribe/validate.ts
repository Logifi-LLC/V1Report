const EMAIL_RE =
  /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;

export type ValidationResult =
  | { ok: true; email: string }
  | { ok: false; error: string };

export function normalizeEmail(raw: unknown): string {
  if (typeof raw !== 'string') return '';
  return raw.trim().toLowerCase();
}

export function validateEmail(raw: unknown): ValidationResult {
  const email = normalizeEmail(raw);
  if (!email) {
    return { ok: false, error: 'Enter an email address.' };
  }
  if (email.length > 320) {
    return { ok: false, error: 'That email address is too long.' };
  }
  if (!EMAIL_RE.test(email)) {
    return { ok: false, error: 'Enter a valid email address.' };
  }
  return { ok: true, email };
}

/** Honeypot filled => treat as bot. Callers should fake success. */
export function isHoneypotTripped(value: unknown): boolean {
  if (value == null) return false;
  if (typeof value !== 'string') return true;
  return value.trim().length > 0;
}
