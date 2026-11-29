import type { VoteConfig } from './config';
import type { GaugeId } from './scoring';

export type PilotScoreRow = {
  gauge: GaugeId;
  month_key: string;
  official_score: number;
  pilot_score: number;
  higher_votes: number;
  lower_votes: number;
  updated_at?: string;
};

export type PilotScoreHistoryRow = {
  gauge: GaugeId;
  month_key: string;
  official_score: number;
  final_pilot_score: number;
  higher_votes: number;
  lower_votes: number;
  snapped_at?: string;
};

export type VoteStore = {
  getScore: (
    gauge: GaugeId,
    monthKey: string
  ) => Promise<PilotScoreRow | null>;
  upsertScore: (row: PilotScoreRow) => Promise<PilotScoreRow>;
  updateScore: (row: PilotScoreRow) => Promise<PilotScoreRow>;
  tryInsertVote: (
    gauge: GaugeId,
    ipHash: string,
    weekKey: string
  ) => Promise<'inserted' | 'duplicate'>;
  getHistory: (
    gauge: GaugeId,
    monthKey: string
  ) => Promise<PilotScoreHistoryRow | null>;
  insertHistory: (row: PilotScoreHistoryRow) => Promise<void>;
};

function asNumber(value: unknown): number {
  if (typeof value === 'number') return value;
  if (typeof value === 'string') return Number(value);
  return NaN;
}

function normalizeScoreRow(raw: Record<string, unknown>): PilotScoreRow {
  return {
    gauge: raw.gauge as GaugeId,
    month_key: String(raw.month_key),
    official_score: asNumber(raw.official_score),
    pilot_score: asNumber(raw.pilot_score),
    higher_votes: asNumber(raw.higher_votes) || 0,
    lower_votes: asNumber(raw.lower_votes) || 0,
    updated_at:
      typeof raw.updated_at === 'string' ? raw.updated_at : undefined,
  };
}

function normalizeHistoryRow(
  raw: Record<string, unknown>
): PilotScoreHistoryRow {
  return {
    gauge: raw.gauge as GaugeId,
    month_key: String(raw.month_key),
    official_score: asNumber(raw.official_score),
    final_pilot_score: asNumber(raw.final_pilot_score),
    higher_votes: asNumber(raw.higher_votes) || 0,
    lower_votes: asNumber(raw.lower_votes) || 0,
    snapped_at:
      typeof raw.snapped_at === 'string' ? raw.snapped_at : undefined,
  };
}

/**
 * Build PostgREST auth headers for either key format:
 * - Legacy JWT `service_role` (eyJ...): apikey + Authorization Bearer
 * - New `sb_secret_...` keys: apikey only (not JWTs; Bearer breaks PostgREST)
 */
export function supabaseAuthHeaders(apiKey: string): Record<string, string> {
  const headers: Record<string, string> = { apikey: apiKey };
  // Compact JWTs have three base64url segments separated by dots.
  if (apiKey.split('.').length === 3) {
    headers.Authorization = `Bearer ${apiKey}`;
  }
  return headers;
}

async function supabaseRequest(
  config: VoteConfig,
  path: string,
  init: RequestInit = {}
): Promise<Response> {
  const url = `${config.supabaseUrl}/rest/v1/${path}`;
  const headers = new Headers(init.headers);
  const auth = supabaseAuthHeaders(config.supabaseServiceRoleKey);
  for (const [key, value] of Object.entries(auth)) {
    headers.set(key, value);
  }
  headers.set('Content-Type', 'application/json');
  // Next.js 14 Data Cache caches GET fetch() indefinitely unless opted out.
  return fetch(url, { ...init, headers, cache: 'no-store' });
}

export function createSupabaseVoteStore(config: VoteConfig): VoteStore {
  return {
    async getScore(gauge, monthKey) {
      const res = await supabaseRequest(
        config,
        `pilot_scores?gauge=eq.${encodeURIComponent(gauge)}&month_key=eq.${encodeURIComponent(monthKey)}&select=*`,
        { method: 'GET', headers: { Accept: 'application/json' } }
      );
      if (!res.ok) {
        throw new Error(`pilot_scores read failed: ${res.status}`);
      }
      const rows = (await res.json()) as Record<string, unknown>[];
      if (!rows.length) return null;
      return normalizeScoreRow(rows[0]);
    },

    async upsertScore(row) {
      const res = await supabaseRequest(config, 'pilot_scores', {
        method: 'POST',
        headers: {
          Prefer: 'resolution=merge-duplicates,return=representation',
        },
        body: JSON.stringify({
          gauge: row.gauge,
          month_key: row.month_key,
          official_score: row.official_score,
          pilot_score: row.pilot_score,
          higher_votes: row.higher_votes,
          lower_votes: row.lower_votes,
          updated_at: new Date().toISOString(),
        }),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(`pilot_scores upsert failed: ${res.status} ${text}`);
      }
      const rows = (await res.json()) as Record<string, unknown>[];
      return normalizeScoreRow(rows[0] ?? row);
    },

    async updateScore(row) {
      const res = await supabaseRequest(
        config,
        `pilot_scores?gauge=eq.${encodeURIComponent(row.gauge)}&month_key=eq.${encodeURIComponent(row.month_key)}`,
        {
          method: 'PATCH',
          headers: { Prefer: 'return=representation' },
          body: JSON.stringify({
            pilot_score: row.pilot_score,
            higher_votes: row.higher_votes,
            lower_votes: row.lower_votes,
            updated_at: new Date().toISOString(),
          }),
        }
      );
      if (!res.ok) {
        const text = await res.text();
        throw new Error(`pilot_scores update failed: ${res.status} ${text}`);
      }
      const rows = (await res.json()) as Record<string, unknown>[];
      return normalizeScoreRow(rows[0] ?? row);
    },

    async tryInsertVote(gauge, ipHash, weekKey) {
      const res = await supabaseRequest(config, 'pilot_votes', {
        method: 'POST',
        headers: { Prefer: 'return=minimal' },
        body: JSON.stringify({
          gauge,
          ip_hash: ipHash,
          week_key: weekKey,
        }),
      });
      if (res.status === 409 || res.status === 23505) {
        return 'duplicate';
      }
      // PostgREST unique violation is typically 409.
      if (!res.ok) {
        const text = await res.text();
        if (/duplicate|unique/i.test(text)) return 'duplicate';
        throw new Error(`pilot_votes insert failed: ${res.status} ${text}`);
      }
      return 'inserted';
    },

    async getHistory(gauge, monthKey) {
      const res = await supabaseRequest(
        config,
        `pilot_score_history?gauge=eq.${encodeURIComponent(gauge)}&month_key=eq.${encodeURIComponent(monthKey)}&select=*`,
        { method: 'GET', headers: { Accept: 'application/json' } }
      );
      if (!res.ok) {
        throw new Error(`pilot_score_history read failed: ${res.status}`);
      }
      const rows = (await res.json()) as Record<string, unknown>[];
      if (!rows.length) return null;
      return normalizeHistoryRow(rows[0]);
    },

    async insertHistory(row) {
      const res = await supabaseRequest(config, 'pilot_score_history', {
        method: 'POST',
        headers: {
          Prefer: 'resolution=ignore-duplicates,return=minimal',
        },
        body: JSON.stringify({
          gauge: row.gauge,
          month_key: row.month_key,
          official_score: row.official_score,
          final_pilot_score: row.final_pilot_score,
          higher_votes: row.higher_votes,
          lower_votes: row.lower_votes,
          snapped_at: new Date().toISOString(),
        }),
      });
      if (!res.ok) {
        const text = await res.text();
        throw new Error(
          `pilot_score_history insert failed: ${res.status} ${text}`
        );
      }
    },
  };
}
