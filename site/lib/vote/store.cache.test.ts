import assert from 'node:assert/strict';
import { afterEach, describe, it } from 'node:test';
import { createSupabaseVoteStore } from './store';

describe('createSupabaseVoteStore fetch cache', () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
  });

  it('passes cache: no-store on every Supabase fetch', async () => {
    const cacheValues: Array<RequestCache | undefined> = [];

    globalThis.fetch = (async (
      _input: RequestInfo | URL,
      init?: RequestInit
    ): Promise<Response> => {
      cacheValues.push(init?.cache);
      return new Response(
        JSON.stringify([
          {
            gauge: 'majors',
            month_key: '2026-11',
            official_score: 67.4,
            pilot_score: 65.4,
            higher_votes: 0,
            lower_votes: 4,
          },
        ]),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }
      );
    }) as typeof fetch;

    const store = createSupabaseVoteStore({
      supabaseUrl: 'https://example.supabase.co',
      supabaseServiceRoleKey: 'sb_secret_test',
      ipHashSalt: 'salt',
    });

    const row = await store.getScore('majors', '2026-11');
    assert.ok(row);
    assert.equal(row.pilot_score, 65.4);
    assert.ok(cacheValues.length >= 1);
    for (const cache of cacheValues) {
      assert.equal(cache, 'no-store');
    }
  });
});
