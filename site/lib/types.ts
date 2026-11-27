export interface GaugeReading {
  score: number;
  zone: 'ice-cold' | 'cold' | 'neutral' | 'warm' | 'hot';
  components?: {
    yoy?: number;
    mom3?: number;
    fyoy?: number;
    fmom3?: number;
  };
}

export interface RegionalCarrier {
  name: string;
  code: string;
  bonus: number | null;
  bonus_context: string;
  minimums_text: string;
  pay_rates: Record<string, number>;
  url: string;
  fetched_at: string;
  confidence: 'low' | 'medium' | 'high';
}

export interface HistoryDataPoint {
  date: string;
  majors: number;
  regionals: number;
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
  bts_as_of: string;
  fred_as_of: string;
  regionals_fetched_at: string;
  
  majors: GaugeReading;
  regionals: GaugeReading & {
    insufficient_data?: boolean;
    n_carriers_with_bonus?: number;
    n_carriers_total?: number;
    bonus_index_k?: number | null;
    bonus_score?: number | null;
    minimums_score?: number | null;
    bonus_weight?: number;
    minimums_weight?: number;
    reason?: string;
  };
  
  regional_carriers: RegionalCarrier[];
  
  history_12m: HistoryDataPoint[];
  
  sources: SourceInfo[];
  
  deliveries_tile?: {
    available: boolean;
    placeholder: boolean;
    reason: string;
  };
  guidance_tile?: {
    available: boolean;
    awaiting_approval?: boolean;
    message?: string;
    items?: Array<{
      airline: string;
      guidance: string;
      source_url: string;
      date: string;
      quarter: string;
    }>;
    summary?: string;
  };
}

export function getZone(score: number): GaugeReading['zone'] {
  if (score < 20) return 'ice-cold';
  if (score < 40) return 'cold';
  if (score < 60) return 'neutral';
  if (score < 80) return 'warm';
  return 'hot';
}

export function getZoneColor(zone: GaugeReading['zone']): string {
  const colors = {
    'ice-cold': '#1e3a8a',
    'cold': '#3b82f6',
    'neutral': '#94a3b8',
    'warm': '#f59e0b',
    'hot': '#dc2626',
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
