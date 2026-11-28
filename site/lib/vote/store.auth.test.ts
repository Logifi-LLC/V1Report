import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import { supabaseAuthHeaders } from './store';

describe('supabaseAuthHeaders', () => {
  it('sends sb_secret_ keys on apikey only', () => {
    const headers = supabaseAuthHeaders('sb_secret_abc123');
    assert.equal(headers.apikey, 'sb_secret_abc123');
    assert.equal(headers.Authorization, undefined);
  });

  it('keeps Bearer for legacy JWT service_role keys', () => {
    const jwt =
      'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJyb2xlIjoic2VydmljZV9yb2xlIn0.sig';
    const headers = supabaseAuthHeaders(jwt);
    assert.equal(headers.apikey, jwt);
    assert.equal(headers.Authorization, `Bearer ${jwt}`);
  });
});
