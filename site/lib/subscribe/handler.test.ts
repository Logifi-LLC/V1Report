import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  handleConfirm,
  handleSubscribe,
  handleUnsubscribe,
} from './handler';
import { createSignedToken } from './tokens';
import { resetRateLimits } from './rateLimit';
import type { SubscribeConfig } from './config';
import type { ResendAudienceClient } from './resendAudience';

const CONFIG: SubscribeConfig = {
  resendApiKey: 're_test',
  audienceId: 'aud_test',
  fromEmail: 'info@logifi.io',
  tokenSecret: 'token-secret',
  appUrl: 'https://v1report.com',
};

function mockClient(
  overrides: Partial<ResendAudienceClient> = {}
): ResendAudienceClient {
  return {
    createPendingContact: async () => ({}),
    confirmContact: async () => undefined,
    unsubscribeContact: async () => undefined,
    sendConfirmationEmail: async () => undefined,
    ...overrides,
  };
}

function jsonRequest(body: unknown, ip = '1.2.3.4'): Request {
  return new Request('https://v1report.com/api/subscribe', {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      'x-forwarded-for': ip,
    },
    body: JSON.stringify(body),
  });
}

describe('handleSubscribe', () => {
  it('returns friendly 503 when config is missing', async () => {
    const result = await handleSubscribe(jsonRequest({ email: 'a@b.co' }), {
      getConfig: () => ({
        ok: false,
        message: 'Email signup is temporarily unavailable. Try again later.',
      }),
    });
    assert.equal(result.status, 503);
    assert.equal(result.body.ok, false);
    assert.match(String(result.body.error), /unavailable/i);
  });

  it('rejects invalid email', async () => {
    const result = await handleSubscribe(jsonRequest({ email: 'nope' }), {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createClient: () => mockClient(),
    });
    assert.equal(result.status, 400);
    assert.equal(result.body.ok, false);
  });

  it('honeypot returns fake success without calling Resend', async () => {
    let called = false;
    const result = await handleSubscribe(
      jsonRequest({ email: 'a@b.co', company: 'Acme' }),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createClient: () =>
          mockClient({
            createPendingContact: async () => {
              called = true;
              return {};
            },
          }),
      }
    );
    assert.equal(result.status, 200);
    assert.equal(result.body.ok, true);
    assert.equal(called, false);
  });

  it('creates pending contact and sends confirmation', async () => {
    const calls: string[] = [];
    const result = await handleSubscribe(
      jsonRequest({ email: 'Pilot@Example.com' }),
      {
        getConfig: () => ({ ok: true, config: CONFIG }),
        createClient: () =>
          mockClient({
            createPendingContact: async (email) => {
              calls.push(`create:${email}`);
              return {};
            },
            sendConfirmationEmail: async (email) => {
              calls.push(`send:${email}`);
            },
          }),
      }
    );
    assert.equal(result.status, 200);
    assert.equal(result.body.ok, true);
    assert.deepEqual(calls, [
      'create:pilot@example.com',
      'send:pilot@example.com',
    ]);
  });

  it('rate-limits repeated requests from one IP', async () => {
    resetRateLimits();
    const deps = {
      getConfig: () => ({ ok: true as const, config: CONFIG }),
      createClient: () => mockClient(),
    };
    for (let i = 0; i < 8; i += 1) {
      const ok = await handleSubscribe(
        jsonRequest({ email: `u${i}@ex.com` }, '9.9.9.9'),
        deps
      );
      assert.equal(ok.status, 200);
    }
    const blocked = await handleSubscribe(
      jsonRequest({ email: 'last@ex.com' }, '9.9.9.9'),
      deps
    );
    assert.equal(blocked.status, 429);
    resetRateLimits();
  });
});

describe('handleConfirm / handleUnsubscribe', () => {
  it('confirms with a valid token', async () => {
    const token = createSignedToken(
      'pilot@example.com',
      'confirm',
      CONFIG.tokenSecret
    );
    const req = new Request(
      `https://v1report.com/api/confirm?token=${encodeURIComponent(token)}`
    );
    let confirmed = '';
    const result = await handleConfirm(req, {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createClient: () =>
        mockClient({
          confirmContact: async (email) => {
            confirmed = email;
          },
        }),
    });
    assert.equal(result.status, 200);
    assert.equal(confirmed, 'pilot@example.com');
  });

  it('unsubscribes with a valid token', async () => {
    const token = createSignedToken(
      'pilot@example.com',
      'unsubscribe',
      CONFIG.tokenSecret
    );
    const req = new Request(
      `https://v1report.com/api/unsubscribe?token=${encodeURIComponent(token)}`
    );
    let unsubscribed = '';
    const result = await handleUnsubscribe(req, {
      getConfig: () => ({ ok: true, config: CONFIG }),
      createClient: () =>
        mockClient({
          unsubscribeContact: async (email) => {
            unsubscribed = email;
          },
        }),
    });
    assert.equal(result.status, 200);
    assert.equal(unsubscribed, 'pilot@example.com');
  });
});
