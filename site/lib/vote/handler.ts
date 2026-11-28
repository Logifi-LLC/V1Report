import {
  getVoteConfig,
  MISSING_CONFIG_MESSAGE,
  type VoteConfig,
} from './config';
import { clientIp, hashIp } from './ipHash';
import { readOfficialScores, type OfficialScores } from './official';
import { checkRateLimit } from '../subscribe/rateLimit';
import { isHoneypotTripped } from '../subscribe/validate';
import {
  applyVote,
  isGaugeId,
  isVoteDirection,
  type GaugeId,
  type VoteDirection,
} from './scoring';
import {
  createSupabaseVoteStore,
  type VoteStore,
  type PilotScoreRow,
} from './store';
import { monthKey, previousMonthKey, weekKey } from './timeKeys';

export type JsonBody = Record<string, unknown>;

export type HandlerResponse = {
  status: number;
  body: JsonBody;
  headers?: Record<string, string>;
};

const BURST_RATE_LIMIT = { limit: 20, windowMs: 60 * 60 * 1000 };

export type VoteDeps = {
  getConfig?: typeof getVoteConfig;
  createStore?: (config: VoteConfig) => VoteStore;
  readOfficial?: () => OfficialScores;
  rateLimit?: typeof checkRateLimit;
  now?: () => Date;
};

function scorePayload(row: PilotScoreRow, week: string) {
  return {
    ok: true,
    available: true,
    gauge: row.gauge,
    month_key: row.month_key,
    official_score: row.official_score,
    pilot_score: row.pilot_score,
    higher_votes: row.higher_votes,
    lower_votes: row.lower_votes,
    week_key: week,
  };
}

/**
 * When the calendar month rolls, snapshot last month's pilot score
 * (if any) into history so it can later be considered as a metric input.
 */
async function maybeSnapshotPreviousMonth(
  store: VoteStore,
  gauge: GaugeId,
  now: Date
): Promise<void> {
  const prev = previousMonthKey(now);
  const existingHistory = await store.getHistory(gauge, prev);
  if (existingHistory) return;

  const prevRow = await store.getScore(gauge, prev);
  if (!prevRow) return;

  await store.insertHistory({
    gauge,
    month_key: prev,
    official_score: prevRow.official_score,
    final_pilot_score: prevRow.pilot_score,
    higher_votes: prevRow.higher_votes,
    lower_votes: prevRow.lower_votes,
  });
}

async function ensureCurrentMonth(
  store: VoteStore,
  gauge: GaugeId,
  official: number,
  now: Date
): Promise<PilotScoreRow> {
  await maybeSnapshotPreviousMonth(store, gauge, now);

  const key = monthKey(now);
  const existing = await store.getScore(gauge, key);
  if (existing) return existing;

  // New month: pilot score starts at the official score.
  return store.upsertScore({
    gauge,
    month_key: key,
    official_score: official,
    pilot_score: official,
    higher_votes: 0,
    lower_votes: 0,
  });
}

function unavailable(): HandlerResponse {
  return {
    status: 503,
    body: {
      ok: false,
      available: false,
      error: MISSING_CONFIG_MESSAGE,
    },
  };
}

export async function handleGetPilotScore(
  request: Request,
  deps: VoteDeps = {}
): Promise<HandlerResponse> {
  const getConfig = deps.getConfig ?? getVoteConfig;
  const createStore = deps.createStore ?? createSupabaseVoteStore;
  const readOfficial = deps.readOfficial ?? readOfficialScores;
  const now = deps.now?.() ?? new Date();

  const configResult = getConfig();
  if (!configResult.ok) return unavailable();

  const url = new URL(request.url);
  const gaugeParam = url.searchParams.get('gauge');
  if (!isGaugeId(gaugeParam)) {
    return {
      status: 400,
      body: {
        ok: false,
        error: 'gauge must be majors or regionals.',
      },
    };
  }

  try {
    const store = createStore(configResult.config);
    const official = readOfficial()[gaugeParam];
    const row = await ensureCurrentMonth(store, gaugeParam, official, now);
    return {
      status: 200,
      body: scorePayload(row, weekKey(now)),
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : 'lookup failed';
    console.error('pilot-score get failed:', message);
    return {
      status: 502,
      body: {
        ok: false,
        available: false,
        error: 'Could not load pilot score right now.',
      },
    };
  }
}

export async function handleVote(
  request: Request,
  deps: VoteDeps = {}
): Promise<HandlerResponse> {
  const getConfig = deps.getConfig ?? getVoteConfig;
  const createStore = deps.createStore ?? createSupabaseVoteStore;
  const readOfficial = deps.readOfficial ?? readOfficialScores;
  const rateLimit = deps.rateLimit ?? checkRateLimit;
  const now = deps.now?.() ?? new Date();

  let payload: JsonBody = {};
  try {
    payload = (await request.json()) as JsonBody;
  } catch {
    return {
      status: 400,
      body: { ok: false, error: 'Invalid vote payload.' },
    };
  }

  // Honeypot: look successful to bots, do nothing.
  if (isHoneypotTripped(payload.company ?? payload.website)) {
    return {
      status: 200,
      body: {
        ok: true,
        ignored: true,
        message: 'Thanks for voting.',
      },
    };
  }

  if (!isGaugeId(payload.gauge) || !isVoteDirection(payload.direction)) {
    return {
      status: 400,
      body: {
        ok: false,
        error: 'Provide gauge (majors|regionals) and direction (higher|lower).',
      },
    };
  }

  const gauge = payload.gauge as GaugeId;
  const direction = payload.direction as VoteDirection;
  const ip = clientIp(request);

  const burst = rateLimit(`vote:${ip}`, BURST_RATE_LIMIT);
  if (!burst.allowed) {
    return {
      status: 429,
      body: {
        ok: false,
        error: 'Too many votes. Try again later.',
      },
      headers: { 'Retry-After': String(burst.retryAfterSec) },
    };
  }

  const configResult = getConfig();
  if (!configResult.ok) return unavailable();

  try {
    const store = createStore(configResult.config);
    const official = readOfficial()[gauge];
    const week = weekKey(now);
    const ipDigest = hashIp(ip, configResult.config.ipHashSalt);

    const voteResult = await store.tryInsertVote(gauge, ipDigest, week);
    if (voteResult === 'duplicate') {
      return {
        status: 429,
        body: {
          ok: false,
          error: 'Already voted this week for this gauge.',
          week_key: week,
        },
      };
    }

    const row = await ensureCurrentMonth(store, gauge, official, now);
    const nextScore = applyVote(row.pilot_score, direction);
    const updated = await store.updateScore({
      ...row,
      pilot_score: nextScore,
      higher_votes: row.higher_votes + (direction === 'higher' ? 1 : 0),
      lower_votes: row.lower_votes + (direction === 'lower' ? 1 : 0),
    });

    return {
      status: 200,
      body: {
        ...scorePayload(updated, week),
        voted: direction,
      },
    };
  } catch (err) {
    const message = err instanceof Error ? err.message : 'vote failed';
    console.error('vote failed:', message);
    return {
      status: 502,
      body: {
        ok: false,
        error: 'Could not record vote right now. Try again later.',
      },
    };
  }
}
