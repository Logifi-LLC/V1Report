import assert from 'node:assert/strict';
import { describe, it } from 'node:test';
import {
  applyVote,
  clampPilotScore,
  SCORE_MAX,
  SCORE_MIN,
  VOTE_STEP,
} from './scoring';

describe('clampPilotScore', () => {
  it('keeps in-range scores to one decimal', () => {
    assert.equal(clampPilotScore(67.4), 67.4);
    assert.equal(clampPilotScore(67.45), 67.5);
  });

  it('clamps below 0 and above 100', () => {
    assert.equal(clampPilotScore(-1), SCORE_MIN);
    assert.equal(clampPilotScore(100.5), SCORE_MAX);
  });

  it('treats non-finite as 0', () => {
    assert.equal(clampPilotScore(Number.NaN), SCORE_MIN);
    assert.equal(clampPilotScore(Number.POSITIVE_INFINITY), SCORE_MIN);
  });
});

describe('applyVote', () => {
  it('moves +0.5 / -0.5', () => {
    assert.equal(applyVote(67.4, 'higher'), 67.4 + VOTE_STEP);
    assert.equal(applyVote(67.4, 'lower'), 67.4 - VOTE_STEP);
  });

  it('clamps at the edges', () => {
    assert.equal(applyVote(0, 'lower'), 0);
    assert.equal(applyVote(0.25, 'lower'), 0);
    assert.equal(applyVote(100, 'higher'), 100);
    assert.equal(applyVote(99.8, 'higher'), 100);
  });
});
