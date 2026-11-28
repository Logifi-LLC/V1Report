import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  isHoneypotTripped,
  normalizeEmail,
  validateEmail,
} from './validate';

describe('validateEmail', () => {
  it('accepts a normal address and normalizes case', () => {
    const result = validateEmail('  Pilot@Example.COM ');
    assert.equal(result.ok, true);
    if (result.ok) assert.equal(result.email, 'pilot@example.com');
  });

  it('rejects empty and malformed addresses', () => {
    assert.equal(validateEmail('').ok, false);
    assert.equal(validateEmail('not-an-email').ok, false);
    assert.equal(validateEmail('@missing.local').ok, false);
    assert.equal(validateEmail('a@b').ok, false);
  });

  it('rejects overly long addresses', () => {
    const longLocal = 'a'.repeat(310);
    const result = validateEmail(`${longLocal}@example.com`);
    assert.equal(result.ok, false);
  });
});

describe('normalizeEmail', () => {
  it('trims and lowercases strings only', () => {
    assert.equal(normalizeEmail('  A@B.C '), 'a@b.c');
    assert.equal(normalizeEmail(null), '');
    assert.equal(normalizeEmail(12), '');
  });
});

describe('isHoneypotTripped', () => {
  it('trips on any non-empty value', () => {
    assert.equal(isHoneypotTripped(''), false);
    assert.equal(isHoneypotTripped('   '), false);
    assert.equal(isHoneypotTripped(undefined), false);
    assert.equal(isHoneypotTripped('bot'), true);
    assert.equal(isHoneypotTripped(1), true);
  });
});
