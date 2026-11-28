export type GaugeId = 'majors' | 'regionals';
export type VoteDirection = 'higher' | 'lower';

export const VOTE_STEP = 0.5;
export const SCORE_MIN = 0;
export const SCORE_MAX = 100;

export function isGaugeId(value: unknown): value is GaugeId {
  return value === 'majors' || value === 'regionals';
}

export function isVoteDirection(value: unknown): value is VoteDirection {
  return value === 'higher' || value === 'lower';
}

/** Clamp a pilot score to the official 0-100 range. */
export function clampPilotScore(score: number): number {
  if (!Number.isFinite(score)) return SCORE_MIN;
  const clamped = Math.min(SCORE_MAX, Math.max(SCORE_MIN, score));
  // Keep one decimal place to match gauge display (e.g. 67.4 + 0.5).
  return Math.round(clamped * 10) / 10;
}

export function applyVote(
  current: number,
  direction: VoteDirection
): number {
  const delta = direction === 'higher' ? VOTE_STEP : -VOTE_STEP;
  return clampPilotScore(current + delta);
}
