export type SubscribeConfig = {
  resendApiKey: string;
  audienceId: string;
  fromEmail: string;
  tokenSecret: string;
  appUrl: string;
};

export type ConfigResult =
  | { ok: true; config: SubscribeConfig }
  | { ok: false; message: string };

const MISSING_CONFIG_MESSAGE =
  'Email signup is temporarily unavailable. Try again later.';

function firstNonEmpty(...values: Array<string | undefined>): string {
  for (const value of values) {
    if (value && value.trim()) return value.trim();
  }
  return '';
}

/**
 * Resolve signup config from env. Missing keys return a friendly failure
 * instead of throwing, so the page and API stay up.
 */
export function getSubscribeConfig(
  env: NodeJS.ProcessEnv = process.env
): ConfigResult {
  const resendApiKey = firstNonEmpty(env.RESEND_API_KEY);
  const audienceId = firstNonEmpty(env.RESEND_AUDIENCE_ID);
  const fromEmail = firstNonEmpty(env.V1_FROM_EMAIL, 'info@logifi.io');
  const tokenSecret = firstNonEmpty(
    env.SUBSCRIBE_TOKEN_SECRET,
    env.APPROVAL_SECRET
  );
  const appUrl = firstNonEmpty(
    env.NEXT_PUBLIC_APP_URL,
    env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${env.VERCEL_PROJECT_PRODUCTION_URL}`
      : undefined,
    env.VERCEL_URL ? `https://${env.VERCEL_URL}` : undefined,
    'https://v1report.com'
  ).replace(/\/$/, '');

  if (!resendApiKey || !audienceId || !tokenSecret) {
    return { ok: false, message: MISSING_CONFIG_MESSAGE };
  }

  return {
    ok: true,
    config: {
      resendApiKey,
      audienceId,
      fromEmail,
      tokenSecret,
      appUrl,
    },
  };
}

export { MISSING_CONFIG_MESSAGE };
