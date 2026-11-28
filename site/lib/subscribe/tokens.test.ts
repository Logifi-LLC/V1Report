import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { createSignedToken, verifySignedToken } from './tokens';

const SECRET = 'test-secret-please-change';

describe('signed tokens', () => {
  it('round-trips confirm tokens', () => {
    const now = 1_700_000_000_000;
    const token = createSignedToken(
      'pilot@example.com',
      'confirm',
      SECRET,
      now
    );
    const verified = verifySignedToken(token, SECRET, 'confirm', now + 1000);
    assert.equal(verified.ok, true);
    if (verified.ok) {
      assert.equal(verified.email, 'pilot@example.com');
      assert.equal(verified.kind, 'confirm');
    }
  });

  it('rejects wrong kind, bad signature, and expiry', () => {
    const now = 1_700_000_000_000;
    const token = createSignedToken(
      'pilot@example.com',
      'confirm',
      SECRET,
      now
    );
    assert.equal(
      verifySignedToken(token, SECRET, 'unsubscribe', now).ok,
      false
    );
    assert.equal(
      verifySignedToken(token, 'other-secret', 'confirm', now).ok,
      false
    );
    assert.equal(
      verifySignedToken(
        token,
        SECRET,
        'confirm',
        now + 49 * 60 * 60 * 1000
      ).ok,
      false
    );
  });
});
