/**
 * Single source of truth for scoring blurbs shown on Home and Methodology.
 * Keep in sync with METHODOLOGY.md / live weights when guidance is active.
 */

export const MAJORS_SCORING = {
  headline:
    'Majors blends four BTS/FRED momentum signals with a 10% forward capacity guidance component when a T-100 capacity baseline is active. Each factor uses its own latest month (FRED is typically one month ahead of BTS).',
  weightsActive:
    'When guidance is active, momentum weights scale to 90% (BTS YoY 13.5%, BTS 3-mo 27%, FRED YoY 13.5%, FRED 3-mo 36%) and capacity guidance is 10%.',
  weightsInactive:
    'Without an active guidance baseline, momentum weights are BTS YoY 15%, BTS 3-mo 30%, FRED YoY 15%, FRED 3-mo 40%.',
  guidanceDetail:
    'Approved quarterly capacity guidance uses verbatim quotes from SEC 8-K Item 2.02 EX-99 exhibits. When a filing gives a range, the scored number is the midpoint (or a documented rule for one-sided bounds such as "less than 2%"). That number is scored as a percentile against BTS T-100 Domestic Segment ASM YoY (majors panel, Spirit excluded, complete quarters only from 2016).',
  bulletsActive: [
    'BTS year-over-year: 13.5%',
    'BTS 3-month momentum: 27%',
    'FRED year-over-year: 13.5%',
    'FRED 3-month momentum: 36%',
    'Forward capacity guidance (SEC): 10%',
  ],
  bulletsInactive: [
    'BTS year-over-year: 15%',
    'BTS 3-month momentum: 30%',
    'FRED year-over-year: 15%',
    'FRED 3-month momentum: 40%',
  ],
};

export const REGIONALS_SCORING = {
  headline:
    'Regionals uses a constant-panel BTS P-1(a) regional headcount series (YoY 30% / 3-mo momentum 70%) plus a bonus overlay from publicly posted recruiting pages.',
  detail:
    'Constant-panel comparisons exclude shutdowns (e.g. ExpressJet Aug 2022). Bonus boost adds 0-20 points when posted bonuses are high. Live recruiting coverage is the carriers with data this month (not a fixed "17-carrier" marketing count). SkyWest and FAPA are excluded by terms.',
  bullets: [
    'Regional headcount YoY: 30%',
    'Regional headcount 3-mo momentum: 70%',
    'Bonus overlay: 0-20 point boost (not a replacement for the BTS base)',
  ],
};

export const ZONES = [
  '0-19: Ice Cold',
  '20-39: Cold',
  '40-59: Neutral',
  '60-79: Warm',
  '80-100: Hot',
];
