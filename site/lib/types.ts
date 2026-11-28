export interface MajorsSubReading {
  score: number;
  as_of?: string | null;
  bts_as_of?: string;
  fred_as_of?: string;
  bts_yoy_pctile?: number;
  fred_yoy_pctile?: number;
  annualized_hires?: number | null;
  year?: number;
  carriers?: Array<{
    carrier: string;
    ytd_hires: number;
    as_of: string;
    annualized?: number;
    source_url?: string;
    source_type?: string;
    carried_forward?: boolean;
    notes?: string;
  }>;
  flags?: string[];
  status?: string;
}

export interface GaugeReading {
  score: number;
  zone: 'ice-cold' | 'cold' | 'neutral' | 'warm' | 'hot';
  guidance_active?: boolean;
  employment_trend?: MajorsSubReading;
  hiring_pace?: MajorsSubReading;
  components?: {
    employment_trend?: number;
    hiring_pace?: number;
    employment_trend_weight?: number;
    hiring_pace_weight?: number;
    bts_yoy_pctile?: number;
    fred_yoy_pctile?: number;
    yoy?: number;
    mom3?: number;
    fyoy?: number;
    fmom3?: number;
    yoy_weight?: number;
    mom3_weight?: number;
    fred_yoy_weight?: number;
    fred_mom3_weight?: number;
    guidance_weight?: number;
    guidance_percentile?: number | null;
    bts_scored_as_of?: string;
    fred_scored_as_of?: string;
    fred_series_latest?: string;
    hiring_pace_as_of?: string | null;
    employment_trend_as_of?: string;
  };
}

export interface RegionalCarrier {
  name: string;
  code: string;
  bonus: number | null;
  bonus_type?: string | null;
  bonus_context: string;
  dec_captain_bonus?: number | null;
  minimums_text: string;
  pay_rates: Record<string, number>;
  url: string;
  fetched_at: string;
  confidence: 'low' | 'medium' | 'high' | 'blocked';
  status_display?: string;
  status_note?: string;
  class_dates?: string[];
  minimums?: Record<string, unknown>;
  excerpts?: string[];
}

export interface HistoryDataPoint {
  date: string;
  majors: number | null;
  regionals: number | null;
  bts_as_of?: string;
  fred_as_of?: string;
}

export interface HistoryRow {
  date: string;
  month: string;
  majors: number | null;
  regionals: number | null;
  bts_majors_yoy_pct: number | null;
  bts_majors_mom3_pct: number | null;
  fred_ces4348100001: number | null;
  regionals_yoy_pct: number | null;
  data_as_of: string;
  bts_as_of?: string;
  fred_as_of?: string;
}

export interface SourceInfo {
  name: string;
  description: string;
  url: string;
  as_of: string;
  frequency: string;
}

export interface V1ReportData {
  generated_at: string;
  /** Last pipeline check time (bumped on weekly no-change refreshes). */
  checked_as_of?: string;
  refresh_kind?: 'no_change' | string;
  bts_as_of: string;
  fred_as_of: string;
  regionals_fetched_at: string;
  fred_scored_as_of?: string;
  score_month_note?: string;
  
  majors: GaugeReading;
  regionals: GaugeReading & {
    base_score?: number;
    bonus_boost?: number;
    yoy?: number;
    mom3?: number;
    yoy_pct?: number;
    mom3_pct?: number;
    yoy_weight?: number;
    mom3_weight?: number;
    bonus_index_k?: number | null;
    n_carriers_with_bonus?: number;
    empfte?: number;
  };
  
  regional_carriers: RegionalCarrier[];
  
  history_12m: HistoryDataPoint[];
  history?: HistoryRow[];
  
  sources: SourceInfo[];
  
  deliveries_tile?: {
    available: boolean;
    latest_quarter?: string;
    latest_quarter_deliveries?: number;
    trailing_12mo?: number;
    yoy_change?: number;
    yoy_pct?: number;
    as_of?: string;
    source_name?: string;
    source_url?: string;
    notes?: string;
    placeholder?: boolean;
    reason?: string;
  };
  guidance_tile?: {
    available: boolean;
    awaiting_approval?: boolean;
    message?: string;
    approved_by?: string;
    approved_date?: string;
    as_of?: string;
    items?: Array<{
      airline: string;
      guidance: string;
      source_url: string;
      date?: string;
      quarter: string;
      ticker?: string;
      panel?: 'majors' | 'regionals';
      verbatim_quote?: string | null;
      http_status?: number;
      filing_date?: string;
    }>;
    summary?: string;
    regionals_informational?: boolean;
    regionals_note?: string;
  };
}

export function getZone(score: number): GaugeReading['zone'] {
  if (score < 20) return 'ice-cold';
  if (score < 40) return 'cold';
  if (score < 60) return 'neutral';
  if (score < 80) return 'warm';
  return 'hot';
}

/** Arc / factor bar colors (may be dark). */
export function getZoneColor(zone: GaugeReading['zone']): string {
  const colors = {
    'ice-cold': '#1e3a8a',
    'cold': '#0891b2',
    'neutral': '#64748b',
    'warm': '#f59e0b',
    'hot': '#dc2626',
  };
  return colors[zone];
}

/**
 * Score number + zone label fills for dark backgrounds.
 * Light tint of each zone so contrast stays >= ~4.5:1 on navy page bg.
 */
export function getZoneTextColor(zone: GaugeReading['zone']): string {
  const colors = {
    'ice-cold': '#93c5fd', // blue-300
    'cold': '#67e8f9', // cyan-300
    'neutral': '#e2e8f0', // slate-200
    'warm': '#fcd34d', // amber-300
    'hot': '#fca5a5', // red-300
  };
  return colors[zone];
}

export function getZoneLabel(zone: GaugeReading['zone']): string {
  const labels = {
    'ice-cold': 'Ice Cold',
    'cold': 'Cold',
    'neutral': 'Neutral',
    'warm': 'Warm',
    'hot': 'Hot',
  };
  return labels[zone];
}
