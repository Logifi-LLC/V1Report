import Gauge from '@/components/Gauge';
import HistoryChart from '@/components/HistoryChart';
import HistoryTable from '@/components/HistoryTable';
import FactorCard from '@/components/FactorCard';
import EmailSignup from '@/components/EmailSignup';
import { HistoryDataPoint, HistoryRow, V1ReportData } from '@/lib/types';
import { formatTimestampET, formatYearMonthUTC } from '@/lib/dates';
import { MAJORS_SCORING, REGIONALS_SCORING, ZONES } from '@/lib/scoringCopy';

// This would normally be fetched from published/latest.json
// For now, we'll use a placeholder that the build script will populate
async function getData(): Promise<V1ReportData> {
  // In production, read from public/data/latest.json
  try {
    const fs = require('fs');
    const path = require('path');
    const dataPath = path.join(process.cwd(), 'public', 'data', 'latest.json');
    
    if (fs.existsSync(dataPath)) {
      const data = JSON.parse(fs.readFileSync(dataPath, 'utf-8'));
      return data;
    }
  } catch (e) {
    console.error('Error loading data:', e);
  }
  
  // Fallback to placeholder
  return {
    generated_at: new Date().toISOString(),
    bts_as_of: '2026-09',
    fred_as_of: '2026-10',
    regionals_fetched_at: new Date().toISOString(),
    majors: {
      score: 67.4,
      zone: 'warm',
      employment_trend: { score: 57.0, as_of: '2026-09', bts_as_of: '2026-09', fred_as_of: '2026-10' },
      hiring_pace: { score: 77.8, as_of: '2026-11-18' },
      components: {
        employment_trend: 57.0,
        hiring_pace: 77.8,
        employment_trend_weight: 0.5,
        hiring_pace_weight: 0.5,
        bts_scored_as_of: '2026-09',
        fred_scored_as_of: '2026-10',
        guidance_weight: 0.0,
      },
      guidance_active: false,
    },
    regionals: {
      score: 14,
      zone: 'ice-cold',
      base_score: 13.5,
      bonus_boost: 0.5,
      yoy: 0.9,
      mom3: -0.9,
      yoy_pct: 25.6,
      mom3_pct: 8.3,
      yoy_weight: 0.3,
      mom3_weight: 0.7,
      bonus_index_k: 5.0,
      n_carriers_with_bonus: 3,
      empfte: 535667
    },
    regional_carriers: [],
    history_12m: [],
    history: [],
    sources: [],
    deliveries_tile: {
      available: false,
      placeholder: true,
      reason: 'No free source available'
    },
    guidance_tile: {
      available: false
    }
  };
}

function chartPoints(data: V1ReportData): HistoryDataPoint[] {
  if (data.history && data.history.length > 0) {
    return data.history.map((row: HistoryRow) => ({
      date: row.date,
      majors: row.majors,
      regionals: row.regionals,
      bts_as_of: row.bts_as_of,
      fred_as_of: row.fred_as_of,
    }));
  }
  return data.history_12m || [];
}

export default async function Home() {
  const data = await getData();
  const historyPoints = chartPoints(data);
  const historyRows: HistoryRow[] =
    data.history && data.history.length > 0
      ? data.history
      : (data.history_12m || []).map((h) => ({
          date: h.date,
          month: h.date.slice(0, 7),
          majors: h.majors,
          regionals: h.regionals,
          bts_majors_yoy_pct: null,
          bts_majors_mom3_pct: null,
          fred_ces4348100001: null,
          regionals_yoy_pct: null,
          data_as_of: h.date.slice(0, 7),
          bts_as_of: h.bts_as_of,
          fred_as_of: h.fred_as_of,
        }));
  
  const formatDate = formatTimestampET;
  const comps = data.majors.components || {};
  const btsScoreMonth = comps.bts_scored_as_of || data.bts_as_of;
  const fredScoreMonth = comps.fred_scored_as_of || data.fred_as_of || data.bts_as_of;
  const fredLatest = comps.fred_series_latest || data.fred_as_of;
  const employmentTrend = data.majors.employment_trend;
  const hiringPace = data.majors.hiring_pace;
  const employmentScore =
    employmentTrend?.score ?? comps.employment_trend ?? 0;
  const hiringPaceScore = hiringPace?.score ?? comps.hiring_pace ?? 0;
  const hiringPaceAsOf =
    hiringPace?.as_of || comps.hiring_pace_as_of || null;
  const carriersWithData = data.regional_carriers.filter(
    (c: any) => c.confidence && c.confidence !== 'blocked'
  );
  
  return (
    <main className="min-h-screen bg-page text-ink">
      {/* Header */}
      <header className="border-b border-gray-800/50 bg-card">
        <div className="max-w-6xl mx-auto px-4 py-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:justify-between lg:items-start">
            <div className="flex-1 v1-enter min-w-0">
              <h1 className="text-3xl sm:text-4xl font-bold text-ink break-words">V1 Report</h1>
              <p className="text-ink-secondary mt-2">Airline Pilot Hiring Meter</p>
              <div className="mt-2 text-sm">
                <a 
                  href="https://www.logifi.io" 
                  target="_blank" 
                  rel="noopener noreferrer"
                  className="text-ink-secondary hover:text-v1 transition-colors"
                >
                  Brought to you by Logifi.io
                </a>
              </div>
            </div>
            <div className="v1-enter shrink-0 w-full lg:w-auto relative">
              <EmailSignup />
            </div>
          </div>
        </div>
      </header>
      
      <div className="max-w-6xl mx-auto px-4 py-10 lg:py-14 space-y-10 lg:space-y-14">
        {/* Current Reading */}
        <section className="v1-enter">
          <div className="grid md:grid-cols-2 gap-8 mb-6">
            <div>
              <Gauge title="Majors" reading={data.majors} />
              <div className="mt-4 grid grid-cols-2 gap-3 text-sm" data-testid="majors-subreadings">
                <div className="rounded-lg border border-gray-800/50 bg-panel p-3">
                  <p className="text-xs text-ink-muted">Employment trend</p>
                  <p className="text-lg font-bold text-ink">{Math.round(employmentScore)}</p>
                  <p className="text-xs text-ink-muted mt-1">
                    BTS {btsScoreMonth}; FRED {fredScoreMonth}
                  </p>
                </div>
                <div className="rounded-lg border border-gray-800/50 bg-panel p-3">
                  <p className="text-xs text-ink-muted">Hiring pace</p>
                  <p className="text-lg font-bold text-ink">{Math.round(hiringPaceScore)}</p>
                  <p className="text-xs text-ink-muted mt-1">
                    {hiringPaceAsOf
                      ? `Hires as of ${hiringPaceAsOf}`
                      : 'Awaiting hire inputs'}
                  </p>
                </div>
              </div>
            </div>
            <Gauge title="Entry-Level / Regionals" reading={data.regionals} />
          </div>
          
          <div className="text-center text-sm text-ink-muted">
            <p>
              Majors employment trend: BTS {btsScoreMonth}; FRED {fredScoreMonth}
              {fredLatest && fredLatest !== fredScoreMonth
                ? ` (series latest ${fredLatest})`
                : ''}
              {hiringPaceAsOf ? `. Hiring pace as of ${hiringPaceAsOf}` : ''}
              .
            </p>
            <p>Regional data as of {formatDate(data.regionals_fetched_at)}</p>
            <p className="mt-2 text-xs">Page generated: {formatDate(data.generated_at)} ET</p>
          </div>
        </section>
        
        {/* Factor Cards */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-4 text-ink">What&apos;s Driving the Scores</h2>
          
          {/* Majors Factors */}
          <div className="mb-6">
            <h3 className="text-lg font-bold mb-3 text-ink">Majors Hiring Factors</h3>
            <div className="grid md:grid-cols-2 gap-4">
              <FactorCard
                name="Employment trend"
                description="BTS and FRED YoY headcount vs fixed 1990-2019 reference"
                score={employmentScore}
                weight={50}
                impact="high"
                dataSource="BTS P-1(a) + FRED CES4348100001"
                asOf={`BTS ${formatYearMonthUTC(btsScoreMonth)}; FRED ${formatYearMonthUTC(fredScoreMonth)}`}
              />
              <FactorCard
                name="Hiring pace"
                description="Big-3 YTD pilot hires, annualized, vs ALPA annual totals"
                score={hiringPaceScore}
                weight={50}
                impact="high"
                dataSource="Carrier / union / recruiter sources"
                asOf={
                  hiringPaceAsOf
                    ? hiringPaceAsOf
                    : formatYearMonthUTC(btsScoreMonth)
                }
              />
            </div>
          </div>
          
          {/* Regionals Factors */}
          <div>
            <h3 className="text-lg font-bold mb-3 text-ink">Regional Hiring Factors</h3>
            <div className="grid md:grid-cols-2 gap-4">
              <FactorCard
                name="Regional Headcount YoY"
                description="Year-over-year employment change at regional carriers"
                score={data.regionals.yoy_pct || 0}
                weight={30}
                impact="medium"
                dataSource="BTS P-1(a) Regional Panel"
                asOf={formatYearMonthUTC(btsScoreMonth)}
              />
              <FactorCard
                name="Regional Headcount 3-Mo Momentum"
                description="Employment trend over recent quarter"
                score={data.regionals.mom3_pct || 0}
                weight={70}
                impact="high"
                dataSource="BTS P-1(a) Regional Panel"
                asOf={formatYearMonthUTC(btsScoreMonth)}
              />
              {data.regionals.bonus_index_k && (
                <FactorCard
                  name="Bonus Boost"
                  description={`Sign-on bonus overlay: $${data.regionals.bonus_index_k}k median adds ${data.regionals.bonus_boost?.toFixed(1)} points`}
                  score={data.regionals.bonus_boost || 0}
                  weight={0}
                  impact="low"
                  dataSource={`${data.regionals.n_carriers_with_bonus} carriers`}
                  asOf={formatDate(data.regionals_fetched_at)}
                  experimental={true}
                />
              )}
            </div>
          </div>
          
          {/* Methodology note */}
          <div className="mt-4 pt-4 border-t border-gray-800/50">
            <h4 className="text-sm font-bold mb-2 text-ink">Understanding the Scores</h4>
            <p className="text-xs text-ink-muted mb-2">
              Zones are the same 0-100 scale for both gauges. Majors employment trend uses a
              fixed 1990-2019 baseline so the 2021-23 boom does not redefine &quot;normal.&quot;
              Hiring pace uses ALPA published annual major-hiring totals as its reference.
            </p>
            <p className="text-xs text-ink-muted mb-2">
              <strong className="text-ink-secondary">Majors</strong>  -  {MAJORS_SCORING.headline}{' '}
              {MAJORS_SCORING.weightsActive}{' '}
              {MAJORS_SCORING.guidanceDetail}
            </p>
            <p className="text-xs text-ink-muted">
              <strong className="text-ink-secondary">Regionals</strong>  -  {REGIONALS_SCORING.headline}{' '}
              {REGIONALS_SCORING.detail}
            </p>
          </div>
        </section>
        
        {/* This Month's Signals */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-6 text-ink">This Month&apos;s Signals</h2>
          
          <div className="grid md:grid-cols-2 gap-6">
            {/* Majors Components */}
            <div className="v1-panel">
              <h3 className="font-bold text-lg mb-3 text-ink">Majors Sub-Readings</h3>
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-ink-muted">Employment trend:</dt>
                  <dd className="font-medium text-ink">{Math.round(employmentScore)}</dd>
                </div>
                <div className="flex justify-between text-xs text-ink-muted">
                  <dt>BTS / FRED as of:</dt>
                  <dd>{btsScoreMonth} / {fredScoreMonth}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-ink-muted">Hiring pace:</dt>
                  <dd className="font-medium text-ink">{Math.round(hiringPaceScore)}</dd>
                </div>
                <div className="flex justify-between text-xs text-ink-muted">
                  <dt>Hires as of:</dt>
                  <dd>{hiringPaceAsOf || 'n/a'}</dd>
                </div>
                {hiringPace?.annualized_hires != null && (
                  <div className="flex justify-between text-xs text-ink-muted">
                    <dt>Annualized Big-3:</dt>
                    <dd>{Math.round(hiringPace.annualized_hires).toLocaleString()}</dd>
                  </div>
                )}
              </dl>
            </div>
            
            {/* Aircraft Deliveries */}
            <div className="v1-panel">
              <h3 className="font-bold text-lg mb-3 text-ink">Aircraft Deliveries</h3>
              {data.deliveries_tile?.available ? (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">{data.deliveries_tile.latest_quarter}:</dt>
                    <dd className="font-medium text-ink">{data.deliveries_tile.latest_quarter_deliveries} aircraft</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">Trailing 12 months:</dt>
                    <dd className="font-medium text-ink">{data.deliveries_tile.trailing_12mo}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">vs Prior year:</dt>
                    <dd className="font-medium text-v1">+{data.deliveries_tile.yoy_change} (+{data.deliveries_tile.yoy_pct?.toFixed(1)}%)</dd>
                  </div>
                  <div className="mt-3 pt-3 border-t border-gray-800/50">
                    <p className="text-xs text-ink-muted">
                      {data.deliveries_tile.notes}
                    </p>
                    <p className="text-xs text-ink-muted mt-1">
                      <a href={data.deliveries_tile.source_url} target="_blank" rel="noopener noreferrer" className="text-v1 hover:underline">
                        {data.deliveries_tile.source_name}
                      </a>
                    </p>
                  </div>
                </dl>
              ) : (
                <p className="text-sm text-ink-muted">No data available</p>
              )}
            </div>
            
            {/* Industry Guidance */}
            <div className="v1-panel bg-panel-deep self-start">
              <h3 className="font-bold text-lg mb-3 text-ink">Industry Guidance</h3>
              {data.guidance_tile?.available && data.guidance_tile.items ? (
                <div>
                  <p className="text-sm mb-3 text-ink-secondary">{data.guidance_tile.summary}</p>
                  <div className="space-y-3 mb-3">
                    {data.guidance_tile.items.map((item, idx) => (
                      <div key={idx} className="text-xs">
                        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                          <a 
                            href={item.source_url} 
                            target="_blank" 
                            rel="noopener noreferrer"
                            className="text-v1 hover:underline font-semibold"
                          >
                            {item.airline}
                            {item.ticker ? ` (${item.ticker})` : ''}
                          </a>
                          {item.panel === 'regionals' && (
                            <span className="text-ink-muted">Regionals · informational</span>
                          )}
                        </div>
                        <p className="text-ink-secondary mt-0.5">
                          {item.guidance}
                          {item.quarter ? ` · ${item.quarter}` : ''}
                        </p>
                        {(item as any).verbatim_quote && (
                          <p className="text-ink-muted mt-0.5 italic">
                            &ldquo;{(item as any).verbatim_quote}&rdquo;
                          </p>
                        )}
                        {(item as any).numeric_rule && (
                          <p className="text-ink-muted mt-0.5">
                            Derived: {(item as any).numeric_rule}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                  {data.guidance_tile.regionals_note && (
                    <p className="text-xs text-ink-muted mb-2">
                      {data.guidance_tile.regionals_note}
                    </p>
                  )}
                  {data.guidance_tile.as_of && (
                    <p className="text-xs text-ink-muted italic">
                      Data as of {data.guidance_tile.as_of}
                    </p>
                  )}
                </div>
              ) : (
                <p className="text-sm text-ink-muted italic">
                  {data.guidance_tile?.awaiting_approval 
                    ? 'Awaiting first approved update' 
                    : 'No recent guidance available'}
                </p>
              )}
            </div>
            
            {/* Regional Hiring */}
            <div className="v1-panel">
              <h3 className="font-bold text-lg mb-3 text-ink">Regional Hiring & Bonuses</h3>
              
              <dl className="space-y-2 text-sm mb-3">
                <div className="flex justify-between">
                  <dt className="text-ink-muted">Base score (BTS):</dt>
                  <dd className="font-medium text-ink">{data.regionals.base_score?.toFixed(1) || '-'}</dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-ink-muted">Bonus boost:</dt>
                  <dd className="font-medium text-ink">+{data.regionals.bonus_boost?.toFixed(1) || 0}</dd>
                </div>
                {data.regionals.bonus_index_k && (
                  <div className="flex justify-between text-xs text-ink-muted">
                    <dt>Bonus index:</dt>
                    <dd>${data.regionals.bonus_index_k}k ({data.regionals.n_carriers_with_bonus} carriers)</dd>
                  </div>
                )}
              </dl>
              
              {data.regional_carriers.length > 0 && (
                <div className="border-t border-gray-800/50 pt-3">
                  <h4 className="text-xs font-bold text-ink-secondary mb-2">Carrier Details</h4>
                  <div className="space-y-2">
                    {data.regional_carriers.map((carrier: any) => (
                      <div key={carrier.code} className="text-xs border-l-2 border-v1/40 pl-2">
                        <div className="font-semibold text-ink">{carrier.name}</div>
                        {carrier.fetch_error ? (
                          <div className="text-hot">Fetch failed: {carrier.fetch_error.substring(0, 50)}...</div>
                        ) : carrier.confidence === 'blocked' ? (
                          <div className="text-ink-muted italic text-xs">
                            {carrier.status_display || 'Unavailable (site blocks automated reads)'}
                          </div>
                        ) : (
                          <>
                            {carrier.bonus ? (
                              <div className="text-ink-secondary">
                                <span className="text-xs uppercase text-ink-muted">
                                  {carrier.bonus_type || 'Sign-on'}
                                </span>{' '}
                                <span className="font-semibold text-ink">
                                  ${carrier.bonus >= 1000 ? `${(carrier.bonus / 1000).toFixed(carrier.bonus % 1000 === 0 ? 0 : 1)}k` : carrier.bonus}
                                </span>
                              </div>
                            ) : (
                              <div className="text-ink-muted italic text-xs">No bonus posted</div>
                            )}
                            {carrier.dec_captain_bonus && (
                              <div className="text-ink-secondary">
                                <span className="text-xs uppercase text-ink-muted">DEC Captain</span>{' '}
                                <span className="font-semibold text-ink">
                                  ${carrier.dec_captain_bonus >= 1000 ? `${(carrier.dec_captain_bonus / 1000).toFixed(0)}k` : carrier.dec_captain_bonus}
                                </span>
                              </div>
                            )}
                            {carrier.minimums_text && (
                              <div className="text-ink-muted text-xs">
                                <span className="uppercase text-ink-muted">Mins</span> {carrier.minimums_text}
                              </div>
                            )}
                            {carrier.class_dates && carrier.class_dates.length > 0 && (
                              <div className="text-ink-muted text-xs">
                                <span className="uppercase text-ink-muted">Class</span> {carrier.class_dates[0]}
                              </div>
                            )}
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
            
          </div>
        </section>
        
        {/* History Chart */}
        {historyPoints.length > 0 && (
          <section className="v1-card v1-enter">
            <h2 className="text-2xl font-bold mb-2 text-ink">History</h2>
            <p className="text-sm text-ink-muted mb-6">
              Majors and Regionals scores. The newest month matches the headline
              gauges; older months use the base series only. Regionals gaps mean
              the month was not computable.
            </p>
            <HistoryChart data={historyPoints} />
          </section>
        )}

        {historyRows.length > 0 && <HistoryTable rows={historyRows} />}
        
        {/* How It's Scored */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-4 text-ink">How It&apos;s Scored</h2>
          
          <div className="prose prose-sm max-w-none prose-invert">
            <h3 className="text-lg font-bold mt-4 text-ink">Majors Gauge</h3>
            <p className="text-ink-secondary">{MAJORS_SCORING.headline}</p>
            <p className="text-ink-secondary">{MAJORS_SCORING.weightsActive}</p>
            <ul className="text-ink-secondary list-disc pl-5 space-y-1">
              {MAJORS_SCORING.bulletsActive.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
            <p className="text-ink-secondary">{MAJORS_SCORING.guidanceDetail}</p>
            
            <h3 className="text-lg font-bold mt-4 text-ink">Regionals Gauge</h3>
            <p className="text-ink-secondary">{REGIONALS_SCORING.headline}</p>
            <ul className="text-ink-secondary list-disc pl-5 space-y-1">
              {REGIONALS_SCORING.bullets.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
            <p className="text-ink-muted text-sm italic mt-2">
              Carriers with recruiting data this month:{' '}
              {carriersWithData.map((c: any) => c.name).join(', ') || 'none'}.{' '}
              {REGIONALS_SCORING.detail}
            </p>
            
            <h3 className="text-lg font-bold mt-4 text-ink">Zones</h3>
            <ul className="text-ink-secondary list-disc pl-5 space-y-1">
              {ZONES.map((z) => (
                <li key={z}>{z}</li>
              ))}
            </ul>
            
            <h3 className="text-lg font-bold mt-4 text-ink">What This Isn&apos;t</h3>
            <p className="text-ink-secondary">
              This is <strong className="text-ink">not</strong> a count of open positions or new-hire class dates. 
              BTS data is all employees (not pilots only) with a ~6-week lag. FRED is industry-wide 
              air transportation employment. Regional bonuses are what carriers post publicly, not 
              necessarily what every new hire receives.
            </p>
          </div>
        </section>
        
        {/* Sources */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-4 text-ink">Sources</h2>
          
          <div className="space-y-3">
            <div>
              <h3 className="font-bold text-ink">BTS Schedule P-1(a)</h3>
              <p className="text-sm text-ink-secondary">
                Monthly carrier employment (EMPFTE). Public domain U.S. government data.
              </p>
              <p className="text-xs text-ink-muted mt-1">
                Score month: {btsScoreMonth} ·{' '}
                <a
                  href="https://www.transtats.bts.gov/Tables.asp?DB_ID=135&DB_Name=Air%20Carrier%20Financial%20Reports%20%28Form%2041%20Financial%20Data%29"
                  className="text-v1 hover:underline"
                >
                  Source
                </a>
                {' '}(Form 41 / Schedule P-1(a) tables)
              </p>
            </div>
            
            <div>
              <h3 className="font-bold text-ink">FRED CES4348100001</h3>
              <p className="text-sm text-ink-secondary">
                All Employees, Air Transportation (thousands, seasonally adjusted).
              </p>
              <p className="text-xs text-ink-muted mt-1">
                Scored on {fredScoreMonth} (own latest month; typically BTS+1); series latest {fredLatest} ·{' '}
                <a href="https://fred.stlouisfed.org/series/CES4348100001" className="text-v1 hover:underline">Source</a>
              </p>
            </div>
            
            <div>
              <h3 className="font-bold text-ink">Regional Airline Recruiting Pages</h3>
              <p className="text-sm text-ink-secondary">
                Publicly posted hiring bonuses and minimums. Carriers with data this month:{' '}
                {carriersWithData.map((c: any) => c.name).join(', ') || 'none'}.
              </p>
              <p className="text-xs text-ink-muted mt-1">
                Historical data (2015-2023) from Wayback Machine snapshots.
              </p>
              <p className="text-xs text-ink-muted mt-1">
                Not included: SkyWest (terms prohibit automated collection), FAPA (not yet granted permission).
              </p>
            </div>
          </div>
        </section>
        
        {/* Footer */}
        <footer className="border-t border-gray-800/50 pt-8 pb-12">
          <div className="text-sm text-ink-muted space-y-3">
            <p>
              This page is information, not career advice. Data is provided as-is from public sources.
            </p>
            
            <p>
              Built by{' '}
              <a href="https://www.logifi.io" target="_blank" rel="noopener noreferrer" className="text-v1 hover:underline font-semibold">
                Logifi
              </a>
              {' '}- Free digital logbook for airline flying.
            </p>
            
            <p className="text-xs text-ink-muted">
              <a href="/methodology/" className="text-v1 hover:underline">
                Methodology
              </a>
              {' '}· Source code:{' '}
              <a href="https://github.com/Logifi-LLC/V1Report" target="_blank" rel="noopener noreferrer" className="text-v1 hover:underline">
                GitHub
              </a>
              {' '}· Generated {formatDate(data.generated_at)} ET
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
