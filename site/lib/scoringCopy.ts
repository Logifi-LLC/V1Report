/**
 * Single source of truth for scoring blurbs shown on Home and Methodology.
 * Keep in sync with METHODOLOGY.md.
 */

export const MAJORS_SCORING = {
  headline:
    'Majors is half employment trend and half hiring pace. Employment trend scores BTS and FRED year-over-year headcount against a fixed 1990-2019 reference (not a rolling 10-year window). Hiring pace annualizes year-to-date pilot hires at Delta, United, and American and scores that pace against ALPA published annual major-hiring totals.',
  weightsActive:
    'Equal weights: employment trend 50%, hiring pace 50%. Capacity guidance is informational only and is not blended into the gauge.',
  weightsInactive:
    'Equal weights: employment trend 50%, hiring pace 50%. Capacity guidance is informational only and is not blended into the gauge.',
  guidanceDetail:
    'Approved quarterly capacity guidance still appears on the Industry Guidance tile (verbatim SEC quotes). It is not a scored Majors component.',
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
