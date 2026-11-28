import { getSubscribeConfig, MISSING_CONFIG_MESSAGE } from './config';
import { checkRateLimit } from './rateLimit';
import { createResendAudienceClient } from './resendAudience';
import { verifySignedToken } from './tokens';
import { isHoneypotTripped, validateEmail } from './validate';

export type JsonBody = Record<string, unknown>;

export type HandlerResponse = {
  status: number;
  body: JsonBody;
  headers?: Record<string, string>;
};

const RATE_LIMIT = { limit: 8, windowMs: 60 * 60 * 1000 };

function clientIp(request: Request): string {
  const forwarded = request.headers.get('x-forwarded-for');
  if (forwarded) return forwarded.split(',')[0]?.trim() || 'unknown';
  return request.headers.get('x-real-ip') || 'unknown';
}

export async function handleSubscribe(
  request: Request,
  deps?: {
    getConfig?: typeof getSubscribeConfig;
    createClient?: typeof createResendAudienceClient;
    rateLimit?: typeof checkRateLimit;
  }
): Promise<HandlerResponse> {
  const getConfig = deps?.getConfig ?? getSubscribeConfig;
  const createClient = deps?.createClient ?? createResendAudienceClient;
  const rateLimit = deps?.rateLimit ?? checkRateLimit;

  let payload: JsonBody = {};
  try {
    payload = (await request.json()) as JsonBody;
  } catch {
    return {
      status: 400,
      body: { ok: false, error: 'Enter a valid email address.' },
    };
  }

  // Honeypot: look successful to bots, do nothing.
  if (isHoneypotTripped(payload.company ?? payload.website)) {
    return {
      status: 200,
      body: {
        ok: true,
        message: 'Check your email to confirm. One message a month, unsubscribe anytime.',
      },
    };
  }

  const validated = validateEmail(payload.email);
  if (!validated.ok) {
    return { status: 400, body: { ok: false, error: validated.error } };
  }

  const limited = rateLimit(`subscribe:${clientIp(request)}`, RATE_LIMIT);
  if (!limited.allowed) {
    return {
      status: 429,
      body: {
        ok: false,
        error: 'Too many signup attempts. Try again later.',
      },
      headers: { 'Retry-After': String(limited.retryAfterSec) },
    };
  }

  const configResult = getConfig();
  if (!configResult.ok) {
    return {
      status: 503,
      body: { ok: false, error: configResult.message },
    };
  }

  try {
    const client = createClient(configResult.config);
    await client.createPendingContact(validated.email);
    await client.sendConfirmationEmail(validated.email);
    return {
      status: 200,
      body: {
        ok: true,
        message:
          'Check your email to confirm. One message a month, unsubscribe anytime.',
      },
    };
  } catch (err) {
    const message =
      err instanceof Error ? err.message : 'Could not complete signup.';
    console.error('subscribe failed:', message);
    return {
      status: 502,
      body: {
        ok: false,
        error: 'Could not complete signup right now. Try again later.',
      },
    };
  }
}

export async function handleConfirm(
  request: Request,
  deps?: {
    getConfig?: typeof getSubscribeConfig;
    createClient?: typeof createResendAudienceClient;
  }
): Promise<HandlerResponse> {
  const getConfig = deps?.getConfig ?? getSubscribeConfig;
  const createClient = deps?.createClient ?? createResendAudienceClient;
  const url = new URL(request.url);
  const token = url.searchParams.get('token') || '';

  const configResult = getConfig();
  if (!configResult.ok) {
    return {
      status: 503,
      body: { ok: false, error: MISSING_CONFIG_MESSAGE },
    };
  }

  const verified = verifySignedToken(
    token,
    configResult.config.tokenSecret,
    'confirm'
  );
  if (!verified.ok) {
    return { status: 400, body: { ok: false, error: verified.error } };
  }

  try {
    const client = createClient(configResult.config);
    await client.confirmContact(verified.email);
    return {
      status: 200,
      body: {
        ok: true,
        message: 'You are subscribed. Expect one email a month when gauges update.',
      },
    };
  } catch (err) {
    const message =
      err instanceof Error ? err.message : 'Could not confirm subscription.';
    console.error('confirm failed:', message);
    return {
      status: 502,
      body: {
        ok: false,
        error: 'Could not confirm right now. Try again later.',
      },
    };
  }
}

export async function handleUnsubscribe(
  request: Request,
  deps?: {
    getConfig?: typeof getSubscribeConfig;
    createClient?: typeof createResendAudienceClient;
  }
): Promise<HandlerResponse> {
  const getConfig = deps?.getConfig ?? getSubscribeConfig;
  const createClient = deps?.createClient ?? createResendAudienceClient;
  const url = new URL(request.url);
  let token = url.searchParams.get('token') || '';

  if (!token && request.method === 'POST') {
    try {
      const contentType = request.headers.get('content-type') || '';
      if (contentType.includes('application/x-www-form-urlencoded')) {
        const form = await request.formData();
        token = String(form.get('token') || '');
      } else if (contentType.includes('application/json')) {
        const body = (await request.json()) as JsonBody;
        token = String(body.token || '');
      }
    } catch {
      // ignore; token stays empty
    }
  }

  const configResult = getConfig();
  if (!configResult.ok) {
    return {
      status: 503,
      body: { ok: false, error: MISSING_CONFIG_MESSAGE },
    };
  }

  const verified = verifySignedToken(
    token,
    configResult.config.tokenSecret,
    'unsubscribe'
  );
  if (!verified.ok) {
    return { status: 400, body: { ok: false, error: verified.error } };
  }

  try {
    const client = createClient(configResult.config);
    await client.unsubscribeContact(verified.email);
    return {
      status: 200,
      body: {
        ok: true,
        message: 'You are unsubscribed. No more V1 Report emails.',
      },
    };
  } catch (err) {
    const message =
      err instanceof Error ? err.message : 'Could not unsubscribe.';
    console.error('unsubscribe failed:', message);
    return {
      status: 502,
      body: {
        ok: false,
        error: 'Could not unsubscribe right now. Try again later.',
      },
    };
  }
}
