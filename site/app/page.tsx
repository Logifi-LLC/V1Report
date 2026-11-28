import Gauge from '@/components/Gauge';
import HistoryChart from '@/components/HistoryChart';
import FactorCard from '@/components/FactorCard';
import { V1ReportData } from '@/lib/types';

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
      score: 17.4,
      zone: 'ice-cold',
      components: {
        yoy: 47.9,
        mom3: 15.1,
        fyoy: 15.1,
        fmom3: 8.4
      }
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

export default async function Home() {
  const data = await getData();
  
  const formatDate = (isoString: string) => {
    return new Date(isoString).toLocaleDateString('en-US', {
      month: 'long',
      day: 'numeric',
      year: 'numeric',
      hour: 'numeric',
      minute: '2-digit',
      timeZone: 'America/New_York'
    });
  };
  
  return (
    <main className="min-h-screen bg-page text-ink">
      {/* Header */}
      <header className="border-b border-gray-800/50 bg-card">
        <div className="max-w-6xl mx-auto px-4 py-6">
          <div className="flex justify-between items-start gap-4">
            <div className="flex-1 v1-enter">
              <h1 className="text-4xl font-bold text-ink">V1 Report</h1>
              <p className="text-ink-secondary mt-2">Airline Pilot Hiring Meter</p>
            </div>
            <div className="text-sm text-ink-muted">
              <a 
                href="https://www.logifi.io" 
                target="_blank" 
                rel="noopener noreferrer"
                className="hover:text-v1 transition-colors"
              >
                Brought to you by Logifi.io
              </a>
            </div>
          </div>
        </div>
      </header>
      
      <div className="max-w-6xl mx-auto px-4 py-10 lg:py-14 space-y-10 lg:space-y-14">
        {/* Current Reading */}
        <section className="v1-enter">
          <div className="grid md:grid-cols-2 gap-8 mb-6">
            <Gauge title="Majors" reading={data.majors} />
            <Gauge title="Entry-Level / Regionals" reading={data.regionals} />
          </div>
          
          <div className="text-center text-sm text-ink-muted">
            <p>Majors data as of {data.bts_as_of} (BTS) / {data.fred_as_of} (FRED)</p>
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
              {data.majors.components && (
                <>
                  <FactorCard
                    name="BTS Year-over-Year Growth"
                    description="Employment change vs. same month last year"
                    score={data.majors.components.yoy || 0}
                    weight={15}
                    impact="medium"
                    dataSource="BTS Schedule P-1(a)"
                    asOf={data.bts_as_of}
                  />
                  <FactorCard
                    name="BTS 3-Month Momentum"
                    description="Employment trend over recent quarter"
                    score={data.majors.components.mom3 || 0}
                    weight={30}
                    impact="high"
                    dataSource="BTS Schedule P-1(a)"
                    asOf={data.bts_as_of}
                  />
                  <FactorCard
                    name="BLS Year-over-Year Growth"
                    description="Industry-wide employment change vs. last year"
                    score={data.majors.components.fyoy || 0}
                    weight={15}
                    impact="medium"
                    dataSource="FRED CES4348100001"
                    asOf={data.fred_as_of}
                  />
                  <FactorCard
                    name="BLS 3-Month Momentum"
                    description="Industry employment trend over recent quarter"
                    score={data.majors.components.fmom3 || 0}
                    weight={40}
                    impact="high"
                    dataSource="FRED CES4348100001"
                    asOf={data.fred_as_of}
                  />
                </>
              )}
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
                asOf={data.bts_as_of}
              />
              <FactorCard
                name="Regional Headcount 3-Mo Momentum"
                description="Employment trend over recent quarter"
                score={data.regionals.mom3_pct || 0}
                weight={70}
                impact="high"
                dataSource="BTS P-1(a) Regional Panel"
                asOf={data.bts_as_of}
              />
              {data.regionals.bonus_index_k && (
                <FactorCard
                  name="Bonus Boost"
                  description={`Sign-on bonus overlay: $${data.regionals.bonus_index_k}k median adds ${data.regionals.bonus_boost?.toFixed(1)} points`}
                  score={data.regionals.bonus_boost || 0}
                  weight={0}
                  impact="low"
                  dataSource={`${data.regionals.n_carriers_with_bonus} carriers`}
                  asOf={new Date(data.regionals_fetched_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
                  experimental={true}
                />
              )}
            </div>
          </div>
          
          {/* Methodology note */}
          <div className="mt-4 pt-4 border-t border-gray-800/50">
            <h4 className="text-sm font-bold mb-2 text-ink">Understanding the Scores</h4>
            <p className="text-xs text-ink-muted mb-2">
              Both gauges use a <strong className="text-ink-secondary">trailing 10-year percentile scale</strong>: a score of 50 means hiring is average for the decade; 
              20s means slower than the decade average (not frozen); 80s means hotter than most of the past 10 years.
            </p>
            <p className="text-xs text-ink-muted mb-2">
              <strong className="text-ink-secondary">Majors</strong> blends four BTS/FRED momentum signals (weights: BTS YoY 13.5%, BTS 3-mo 27%, FRED YoY 13.5%, FRED 3-mo 36%, scaled from 15/30/15/40)
              plus a <strong className="text-ink-secondary">10% forward capacity guidance component</strong> when a real capacity baseline is available.
              Approved quarterly guidance (verbatim from SEC 8-K EX-99 exhibits) is scored as a percentile against BTS T-100 Domestic Segment capacity growth (ASM = seats x distance, majors panel, Spirit excluded, trailing ~10 years from 2016).
              The percentile uses the full trailing history of complete quarters only (including COVID; incomplete lagging quarters with fewer than 3 months are dropped).
              For description, the baseline is summarized by median YoY and a typical range from 2016-2019 plus 2023-2026 (not the COVID-skewed mean).
              The component activates only with at least 12 baseline quarters and at least 3 carriers with approved guidance; otherwise momentum signals renormalize to 100%.
            </p>
            <p className="text-xs text-ink-muted">
              <strong className="text-ink-secondary">Regionals</strong> uses a 17-carrier BTS regional panel with constant-panel YoY/3-mo momentum 
              (30% / 70% weights) plus bonus overlay. Constant-panel excludes shutdowns from comparisons 
              (ExpressJet Aug 2022: pilots moved to other carriers, not hiring freeze). 
              Bonus boost adds 0-20 points when bonuses are high.
            </p>
          </div>
        </section>
        
        {/* This Month's Signals */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-6 text-ink">This Month&apos;s Signals</h2>
          
          <div className="grid md:grid-cols-2 gap-6">
            {/* Majors Components */}
            <div className="v1-panel">
              <h3 className="font-bold text-lg mb-3 text-ink">Majors Hiring Pace</h3>
              {data.majors.components && (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">Year-over-year:</dt>
                    <dd className="font-medium text-ink">{Math.round(data.majors.components.yoy || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">3-month momentum:</dt>
                    <dd className="font-medium text-ink">{Math.round(data.majors.components.mom3 || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">FRED YoY:</dt>
                    <dd className="font-medium text-ink">{Math.round(data.majors.components.fyoy || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-ink-muted">FRED 3-mo momentum:</dt>
                    <dd className="font-medium text-ink">{Math.round(data.majors.components.fmom3 || 0)}</dd>
                  </div>
                </dl>
              )}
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
                        ) : (
                          <>
                            {carrier.bonus ? (
                              <div className="text-ink-secondary">
                                <span className="text-xs uppercase text-ink-muted">Sign-on</span>{' '}
                                <span className="font-semibold text-ink">
                                  ${carrier.bonus >= 1000 ? `${(carrier.bonus / 1000).toFixed(carrier.bonus % 1000 === 0 ? 0 : 1)}k` : carrier.bonus} {carrier.bonus_type || 'FO'}
                                </span>
                              </div>
                            ) : (
                              <div className="text-ink-muted italic text-xs">No bonus posted</div>
                            )}
                            {carrier.dec_captain_bonus && (
                              <div className="text-ink-secondary">
                                <span className="text-xs uppercase text-ink-muted">Retention</span>{' '}
                                <span className="font-semibold text-ink">
                                  ${carrier.dec_captain_bonus >= 1000 ? `${(carrier.dec_captain_bonus / 1000).toFixed(0)}k` : carrier.dec_captain_bonus} DEC Captain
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
        {data.history_12m.length > 0 && (
          <section className="v1-card v1-enter">
            <h2 className="text-2xl font-bold mb-6 text-ink">12-Month History</h2>
            <HistoryChart data={data.history_12m} />
          </section>
        )}
        
        {/* How It's Scored */}
        <section className="v1-card v1-enter">
          <h2 className="text-2xl font-bold mb-4 text-ink">How It&apos;s Scored</h2>
          
          <div className="prose prose-sm max-w-none prose-invert">
            <h3 className="text-lg font-bold mt-4 text-ink">Majors Gauge</h3>
            <p className="text-ink-secondary">
              Based on BTS Schedule P-1(a) full-time equivalent employees (all occupations, not pilots only) 
              and FRED series CES4348100001 (All Employees, Air Transportation). The score is a weighted 
              percentile vs trailing 10 years:
            </p>
            <ul className="text-ink-secondary list-disc pl-5 space-y-1">
              <li>Year-over-year change: 15%</li>
              <li>3-month momentum: 30%</li>
              <li>FRED year-over-year: 15%</li>
              <li>FRED 3-month momentum: 40%</li>
            </ul>
            <p className="text-ink-secondary">
              Shut-down carriers (collapsed below 20% of peak) are excluded after the collapse.
            </p>
            
            <h3 className="text-lg font-bold mt-4 text-ink">Regionals Gauge</h3>
            <p className="text-ink-secondary">
              Based on posted hiring bonuses from regional airline recruiting pages. The score is the 
              expanding-window percentile of the median bonus across carriers. Bonuses are forward-filled 
              up to 6 months. Minimum 18 months of history required.
            </p>
            <p className="text-ink-muted text-sm italic mt-2">
              Note: Hiring minimums are shown in the table but not scored. The regional bonus index 
              from 2015-2023 is based on Wayback Machine snapshots (1-3 carriers). Live tracking includes 
              Endeavor, Envoy, Piedmont, Mesa, PSA, Republic, and Air Wisconsin.
            </p>
            
            <h3 className="text-lg font-bold mt-4 text-ink">Zones</h3>
            <ul className="text-ink-secondary list-disc pl-5 space-y-1">
              <li>0-19: Ice Cold</li>
              <li>20-39: Cold</li>
              <li>40-59: Neutral</li>
              <li>60-79: Warm</li>
              <li>80-100: Hot</li>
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
                Latest: {data.bts_as_of} · <a href="https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF" className="text-v1 hover:underline">Source</a>
              </p>
            </div>
            
            <div>
              <h3 className="font-bold text-ink">FRED CES4348100001</h3>
              <p className="text-sm text-ink-secondary">
                All Employees, Air Transportation (thousands, seasonally adjusted).
              </p>
              <p className="text-xs text-ink-muted mt-1">
                Latest: {data.fred_as_of} · <a href="https://fred.stlouisfed.org/series/CES4348100001" className="text-v1 hover:underline">Source</a>
              </p>
            </div>
            
            <div>
              <h3 className="font-bold text-ink">Regional Airline Recruiting Pages</h3>
              <p className="text-sm text-ink-secondary">
                Publicly posted hiring bonuses and minimums from 7 carriers: Endeavor Air, Envoy Air, Piedmont Airlines,
                Mesa Airlines, PSA Airlines, Republic Airways, Air Wisconsin.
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
