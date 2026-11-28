import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { handleGetPilotScore, handleVote } from './handler';
import type { VoteConfig } from './config';
import { resetRateLimits } from '../subscribe/rateLimit';
import type { PilotScoreHistoryRow, PilotScoreRow, VoteStore } from './store';

const CONFIG: VoteConfig = {
  supabaseUrl: 'https://example.supabase.co',
  supabaseServiceRoleKey: 'service-role',
  ipHashSalt: 'test-salt',
};

function jsonRequest(
  body: unknown,
  ip = '1.2.3.4',
  url = 'https://v1report.com/api/vote/'
): Request {
  return new Request(url, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      'x-forwarded-for': ip,
    },
    body: JSON.stringify(body),
  });
}

function getRequest(
  gauge: string,
  ip = '1.2.3.4'
): Request {
  return new Request(
    `https://v1report.com/api/pilot-score/?gauge=${encodeURIComponent(gauge)}`,
    {
      method: 'GET',
      headers: { 'x-forwarded-for': ip },
    }
  );
}

function memoryStore(seed: PilotScoreRow[] = []): VoteStore {
  const scores = new Map<string, PilotScoreRow>();
  const votes = new Set<string>();
  const history = new Map<string, PilotScoreHistoryRow>();

  for (const row of seed) {
    scores.set(`${row.gauge}:${row.month_key}`, { ...row });
  }

  return {
    async getScore(gauge, monthKey) {
      return scores.get(`${gauge}:${monthKey}`) ?? null;
    },
    async upsertScore(row) {
      const next = { ...row };
      scores.set(`${row.gauge}:${row.month_key}`, next);
      return next;
    },
    async updateScore(row) {
      const next = { ...row };
      scores.set(`${row.gauge}:${row.month_key}`, next);
      return next;
    },
    async tryInsertVote(gauge, ipHash, weekKey) {
      const key = `${gauge}:${ipHash}:${weekKey}`;
      if (votes.has(key)) return 'duplicate';
      votes.add(key);
      return 'inserted';
    },
    async getHistory(gauge, monthKey) {
      return history.get(`${gauge}:${monthKey}`) ?? null;
    },
    async insertHistory(row) {
      history.set(`${row.gauge}:${row.month_key}`, { ...row });
    },
  };
}

describe('handleGetPilotScore', () => {
  it('returns unavailable when config is missing', async () => {
    const result = await handleGetPilotScore(getRequest('majors'), {
      getConfig: () => ({
        ok: false,
        message: 'Pilot score voting is temporarily unavailable.',
      }),
    });
    assert.equal(result.status, 503);
    assert.equal(result.body.available, false);
  });

  it('rejects bad gauge', async () => {
    const result = await handleGetPilotScore(getRequest('cargo'), {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createStore: () => memoryStore(),
      readOfficial: () => ({ majors: 67.4, regionals: 14 }),
    });
    assert.equal(result.status, 400);
  });

  it('seeds pilot score from official on first read', async () => {
    const store = memoryStore();
    const result = await handleGetPilotScore(getRequest('majors'), {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createStore: () => store,
      readOfficial: () => ({ majors: 67.4, regionals: 14 }),
      now: () => new Date('2026-11-15T12:00:00Z'),
    });
    assert.equal(result.status, 200);
    assert.equal(result.body.pilot_score, 67.4);
    assert.equal(result.body.official_score, 67.4);
    assert.equal(result.body.month_key, '2026-11');
    assert.equal(result.body.higher_votes, 0);
  });
});

describe('handleVote', () => {
  it('honeypot returns fake success without changing score', async () => {
    let updated = false;
    const store = memoryStore([
      {
        gauge: 'majors',
        month_key: '2026-11',
        official_score: 67.4,
        pilot_score: 67.4,
        higher_votes: 0,
        lower_votes: 0,
      },
    ]);
    const wrapped: VoteStore = {
      ...store,
      async updateScore(row) {
        updated = true;
        return store.updateScore(row);
      },
    };

    const result = await handleVote(
      jsonRequest({ gauge: 'majors', direction: 'higher', company: 'Acme' }),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createStore: () => wrapped,
        readOfficial: () => ({ majors: 67.4, regionals: 14 }),
        now: () => new Date('2026-11-15T12:00:00Z'),
      }
    );
    assert.equal(result.status, 200);
    assert.equal(result.body.ignored, true);
    assert.equal(updated, false);
  });

  it('applies higher vote and clamps later', async () => {
    resetRateLimits();
    const store = memoryStore([
      {
        gauge: 'majors',
        month_key: '2026-11',
        official_score: 99.8,
        pilot_score: 99.8,
        higher_votes: 0,
        lower_votes: 0,
      },
    ]);

    const first = await handleVote(
      jsonRequest({ gauge: 'majors', direction: 'higher' }, '9.9.9.1'),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createStore: () => store,
        readOfficial: () => ({ majors: 99.8, regionals: 14 }),
        now: () => new Date('2026-11-15T12:00:00Z'),
      }
    );
    assert.equal(first.status, 200);
    assert.equal(first.body.pilot_score, 100);
    assert.equal(first.body.higher_votes, 1);

    const second = await handleVote(
      jsonRequest({ gauge: 'majors', direction: 'higher' }, '9.9.9.1'),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createStore: () => store,
        readOfficial: () => ({ majors: 99.8, regionals: 14 }),
        now: () => new Date('2026-11-15T12:00:00Z'),
      }
    );
    assert.equal(second.status, 429);
    assert.match(String(second.body.error), /Already voted/i);
  });

  it('rate-limits distinct IPs only by burst bucket after weekly vote', async () => {
    resetRateLimits();
    const store = memoryStore([
      {
        gauge: 'regionals',
        month_key: '2026-11',
        official_score: 14,
        pilot_score: 14,
        higher_votes: 0,
        lower_votes: 0,
      },
    ]);

    const lower = await handleVote(
      jsonRequest({ gauge: 'regionals', direction: 'lower' }, '5.5.5.5'),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createStore: () => store,
        readOfficial: () => ({ majors: 67.4, regionals: 14 }),
        now: () => new Date('2026-11-15T12:00:00Z'),
      }
    );
    assert.equal(lower.status, 200);
    assert.equal(lower.body.pilot_score, 13.5);
    assert.equal(lower.body.lower_votes, 1);

    const otherIp = await handleVote(
      jsonRequest({ gauge: 'regionals', direction: 'lower' }, '5.5.5.6'),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createStore: () => store,
        readOfficial: () => ({ majors: 67.4, regionals: 14 }),
        now: () => new Date('2026-11-15T12:00:00Z'),
      }
    );
    assert.equal(otherIp.status, 200);
    assert.equal(otherIp.body.pilot_score, 13);
  });

  it('snapshots previous month when a new month starts', async () => {
    resetRateLimits();
    const store = memoryStore([
      {
        gauge: 'majors',
        month_key: '2026-10',
        official_score: 60,
        pilot_score: 61.5,
        higher_votes: 4,
        lower_votes: 1,
      },
    ]);

    const result = await handleGetPilotScore(getRequest('majors'), {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createStore: () => store,
      readOfficial: () => ({ majors: 67.4, regionals: 14 }),
      now: () => new Date('2026-11-01T00:00:00Z'),
    });
    assert.equal(result.status, 200);
    assert.equal(result.body.month_key, '2026-11');
    assert.equal(result.body.pilot_score, 67.4);

    const hist = await store.getHistory('majors', '2026-10');
    assert.ok(hist);
    assert.equal(hist?.final_pilot_score, 61.5);
    assert.equal(hist?.higher_votes, 4);
  });
});
