import crypto from 'node:crypto';

const TOKEN_TTL_MS = 48 * 60 * 60 * 1000; // 48 hours for confirm
const UNSUBSCRIBE_TTL_MS = 365 * 24 * 60 * 60 * 1000; // 1 year

export type TokenKind = 'confirm' | 'unsubscribe';

function sign(payload: string, secret: string): string {
  return crypto.createHmac('sha256', secret).update(payload).digest('hex');
}

export function createSignedToken(
  email: string,
  kind: TokenKind,
  secret: string,
  nowMs: number = Date.now()
): string {
  const payload = `${kind}:${email}:${nowMs}`;
  const signature = sign(payload, secret);
  return Buffer.from(`${payload}:${signature}`).toString('base64url');
}

export type TokenVerifyResult =
  | { ok: true; email: string; kind: TokenKind; issuedAt: number }
  | { ok: false; error: string };

export function verifySignedToken(
  token: string,
  secret: string,
  expectedKind: TokenKind,
  nowMs: number = Date.now()
): TokenVerifyResult {
  try {
    const decoded = Buffer.from(token, 'base64url').toString('utf8');
    const parts = decoded.split(':');
    if (parts.length !== 4) {
      return { ok: false, error: 'Invalid confirmation link.' };
    }
    const [kind, email, issuedAtRaw, signature] = parts;
    if (kind !== expectedKind) {
      return { ok: false, error: 'Invalid confirmation link.' };
    }
    if (!email || !EMAIL_SHAPE.test(email)) {
      return { ok: false, error: 'Invalid confirmation link.' };
    }
    const issuedAt = Number(issuedAtRaw);
    if (!Number.isFinite(issuedAt)) {
      return { ok: false, error: 'Invalid confirmation link.' };
    }
    const payload = `${kind}:${email}:${issuedAt}`;
    const expected = sign(payload, secret);
    const sigBuf = Buffer.from(signature);
    const expBuf = Buffer.from(expected);
    if (
      sigBuf.length !== expBuf.length ||
      !crypto.timingSafeEqual(sigBuf, expBuf)
    ) {
      return { ok: false, error: 'Invalid confirmation link.' };
    }
    const ttl = expectedKind === 'confirm' ? TOKEN_TTL_MS : UNSUBSCRIBE_TTL_MS;
    if (nowMs - issuedAt > ttl) {
      return { ok: false, error: 'This link has expired. Sign up again.' };
    }
    return { ok: true, email, kind: expectedKind, issuedAt };
  } catch {
    return { ok: false, error: 'Invalid confirmation link.' };
  }
}

const EMAIL_SHAPE =
  /^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)+$/;

export { TOKEN_TTL_MS, UNSUBSCRIBE_TTL_MS };
