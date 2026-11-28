/**
 * Single source of truth for scoring blurbs shown on Home and Methodology.
 * Keep in sync with METHODOLOGY.md.
 */

export const MAJORS_SCORING = {
  headline:
    'Majors is 50% employment trend and 50% hiring pace. Employment trend: BTS and FRED YoY headcount vs a fixed 1990-2019 reference. Hiring pace: Big-3 YTD hires, annualized, scored against ALPA annual major-hiring totals.',
  weightsActive:
    'Weights: employment trend 50%, hiring pace 50%. Capacity guidance is on the Industry Guidance tile and is not scored.',
  weightsInactive:
    'Weights: employment trend 50%, hiring pace 50%. Capacity guidance is on the Industry Guidance tile and is not scored.',
  guidanceDetail:
    'SEC capacity quotes appear on the Industry Guidance tile. They are not scored.',
  bulletsActive: [
    'Employment trend (BTS + FRED YoY vs 1990-2019): 50%',
    'Hiring pace (Big-3 YTD annualized vs ALPA annual totals): 50%',
  ],
  bulletsInactive: [
    'Employment trend (BTS + FRED YoY vs 1990-2019): 50%',
    'Hiring pace (Big-3 YTD annualized vs ALPA annual totals): 50%',
  ],
};

export const REGIONALS_SCORING = {
  headline:
    'Regionals: constant-panel BTS P-1(a) headcount (YoY 30%, 3-mo momentum 70%) plus a bonus overlay from public recruiting pages.',
  detail:
    'Shutdowns are dropped from the panel (e.g. ExpressJet Aug 2022). Bonus overlay adds 0-20 points from posted bonuses. Coverage is whoever posts this month. SkyWest and FAPA are excluded by terms.',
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
