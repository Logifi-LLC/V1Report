export type VoteConfig = {
  supabaseUrl: string;
  supabaseServiceRoleKey: string;
  ipHashSalt: string;
};

export type ConfigResult =
  | { ok: true; config: VoteConfig }
  | { ok: false; message: string };

export const MISSING_CONFIG_MESSAGE =
  'Pilot score voting is temporarily unavailable.';

function firstNonEmpty(...values: Array<string | undefined>): string {
  for (const value of values) {
    if (value && value.trim()) return value.trim();
  }
  return '';
}

/**
 * Resolve vote storage config from env. Missing keys return a friendly
 * failure so the page stays up and the widget can hide itself.
 */
export function getVoteConfig(
  env: NodeJS.ProcessEnv = process.env
): ConfigResult {
  const supabaseUrl = firstNonEmpty(
    env.SUPABASE_URL,
    env.NEXT_PUBLIC_SUPABASE_URL
  ).replace(/\/$/, '');
  // Prefer the new secret key name; keep SERVICE_ROLE for existing Vercel env.
  const supabaseServiceRoleKey = firstNonEmpty(
    env.SUPABASE_SERVICE_ROLE_KEY,
    env.SUPABASE_SECRET_KEY
  );
  const ipHashSalt = firstNonEmpty(
    env.VOTE_IP_HASH_SALT,
    env.SUBSCRIBE_TOKEN_SECRET,
    env.APPROVAL_SECRET,
    'v1-report-vote-salt'
  );

  if (!supabaseUrl || !supabaseServiceRoleKey) {
    return { ok: false, message: MISSING_CONFIG_MESSAGE };
  }

  return {
    ok: true,
    config: {
      supabaseUrl,
      supabaseServiceRoleKey,
      ipHashSalt,
    },
  };
}
