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
      score: 0.0,
      zone: 'ice-cold',
      bonus_index_k: 15.0,
      n_carriers_with_bonus: 1,
      n_carriers_total: 6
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
    <main className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-200">
        <div className="max-w-6xl mx-auto px-4 py-6">
          <h1 className="text-4xl font-bold text-gray-900">V1 Report</h1>
          <p className="text-gray-600 mt-2">Airline Pilot Hiring Meter</p>
        </div>
      </header>
      
      <div className="max-w-6xl mx-auto px-4 py-8 space-y-12">
        {/* Current Reading */}
        <section>
          <div className="grid md:grid-cols-2 gap-8 mb-6">
            <Gauge title="Majors" reading={data.majors} />
            <Gauge title="Entry-Level / Regionals" reading={data.regionals} />
          </div>
          
          <div className="text-center text-sm text-gray-600">
            <p>Majors data as of {data.bts_as_of} (BTS) / {data.fred_as_of} (FRED)</p>
            <p>Regional data as of {formatDate(data.regionals_fetched_at)}</p>
            <p className="mt-2 text-xs">Page generated: {formatDate(data.generated_at)} ET</p>
          </div>
        </section>
        
        {/* Factor Cards */}
        <section className="bg-white rounded-lg shadow-sm p-6">
          <h2 className="text-2xl font-bold mb-4">What&apos;s Driving the Scores</h2>
          
          {/* Majors Factors */}
          <div className="mb-6">
            <h3 className="text-lg font-semibold mb-3">Majors Hiring Factors</h3>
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
          {!data.regionals.insufficient_data && (
            <div>
              <h3 className="text-lg font-semibold mb-3">Regional Hiring Factors</h3>
              <div className="grid md:grid-cols-2 gap-4">
                <FactorCard
                  name="Sign-on Bonus Index"
                  description="Median new-hire FO and cadet bonuses across carriers"
                  score={data.regionals.bonus_score || 0}
                  weight={85}
                  impact="high"
                  dataSource={`${data.regionals.n_carriers_with_bonus} carriers`}
                  asOf={new Date(data.regionals_fetched_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
                />
                <FactorCard
                  name="Hiring Minimums"
                  description="Total time and certificate requirements"
                  score={data.regionals.minimums_score || 50}
                  weight={15}
                  impact="low"
                  dataSource="Carrier recruiting pages"
                  asOf={new Date(data.regionals_fetched_at).toLocaleDateString('en-US', { month: 'short', year: 'numeric' })}
                  experimental={true}
                />
              </div>
            </div>
          )}
          
          {/* Methodology note */}
          <div className="mt-4 pt-4 border-t">
            <h4 className="text-sm font-semibold mb-2">Where the weights come from</h4>
            <p className="text-xs text-gray-600">
              <strong>Majors weights</strong> (15% / 30% / 15% / 40%) were chosen by 10-year backtest 
              to maximize correlation with major airline hiring announcements and staffing changes.
              {' '}
              <strong>Regionals split</strong> (85% bonuses / 15% minimums) is a judgment call: 
              bonuses are the primary hiring signal; minimums add context but aren&apos;t backtested.
            </p>
          </div>
        </section>
        
        {/* This Month's Signals */}
        <section className="bg-white rounded-lg shadow-sm p-6">
          <h2 className="text-2xl font-bold mb-6">This Month&apos;s Signals</h2>
          
          <div className="grid md:grid-cols-2 gap-6">
            {/* Majors Components */}
            <div className="border rounded-lg p-4">
              <h3 className="font-semibold text-lg mb-3">Majors Hiring Pace</h3>
              {data.majors.components && (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <dt className="text-gray-600">Year-over-year:</dt>
                    <dd className="font-medium">{Math.round(data.majors.components.yoy || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">3-month momentum:</dt>
                    <dd className="font-medium">{Math.round(data.majors.components.mom3 || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">FRED YoY:</dt>
                    <dd className="font-medium">{Math.round(data.majors.components.fyoy || 0)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">FRED 3-mo momentum:</dt>
                    <dd className="font-medium">{Math.round(data.majors.components.fmom3 || 0)}</dd>
                  </div>
                </dl>
              )}
            </div>
            
            {/* Aircraft Deliveries - Placeholder */}
            <div className="border rounded-lg p-4 bg-gray-50">
              <h3 className="font-semibold text-lg mb-3">Aircraft Deliveries</h3>
              {data.deliveries_tile?.placeholder ? (
                <div>
                  <p className="text-sm text-gray-600 italic mb-2">
                    Placeholder: No free public source available
                  </p>
                  <p className="text-xs text-gray-500">
                    {data.deliveries_tile.reason}
                  </p>
                </div>
              ) : (
                <p className="text-sm text-gray-600">No data available</p>
              )}
            </div>
            
            {/* Industry Guidance */}
            <div className="border rounded-lg p-4 bg-gray-50">
              <h3 className="font-semibold text-lg mb-3">Industry Guidance</h3>
              {data.guidance_tile?.available && data.guidance_tile.items ? (
                <div>
                  <p className="text-sm mb-3">{data.guidance_tile.summary}</p>
                  <div className="space-y-2">
                    {data.guidance_tile.items.slice(0, 2).map((item, idx) => (
                      <div key={idx} className="text-xs">
                        <div className="font-medium text-gray-700">{item.airline} ({item.quarter})</div>
                        <div className="text-gray-600">{item.guidance}</div>
                        <a 
                          href={item.source_url} 
                          target="_blank" 
                          rel="noopener noreferrer"
                          className="text-blue-600 hover:underline"
                        >
                          Source →
                        </a>
                      </div>
                    ))}
                  </div>
                </div>
              ) : (
                <p className="text-sm text-gray-600 italic">
                  {data.guidance_tile?.awaiting_approval 
                    ? 'Awaiting first approved update' 
                    : 'No recent guidance available'}
                </p>
              )}
            </div>
            
            {/* Regional Hiring */}
            <div className="border rounded-lg p-4">
              <h3 className="font-semibold text-lg mb-3">Regional Hiring & Bonuses</h3>
              
              {data.regionals.insufficient_data ? (
                <div className="mb-3">
                  <div className="bg-yellow-50 border border-yellow-200 rounded p-3 mb-3">
                    <p className="text-sm text-yellow-800 font-medium">⚠️ Insufficient Data</p>
                    <p className="text-xs text-yellow-700 mt-1">{data.regionals.reason}</p>
                  </div>
                  <dl className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <dt className="text-gray-600">Carriers with bonus:</dt>
                      <dd className="font-medium">{data.regionals.n_carriers_with_bonus}/{data.regionals.n_carriers_total}</dd>
                    </div>
                  </dl>
                </div>
              ) : (
                <dl className="space-y-2 text-sm mb-3">
                  <div className="flex justify-between">
                    <dt className="text-gray-600">Bonus index:</dt>
                    <dd className="font-medium">${data.regionals.bonus_index_k}k</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">Carriers posting:</dt>
                    <dd className="font-medium">{data.regionals.n_carriers_with_bonus}/{data.regionals.n_carriers_total}</dd>
                  </div>
                  {data.regionals.minimums_score && (
                    <div className="flex justify-between text-xs text-gray-500">
                      <dt>Minimums factor:</dt>
                      <dd>{data.regionals.minimums_score} (weight: {((data.regionals.minimums_weight || 0.15) * 100).toFixed(0)}%)</dd>
                    </div>
                  )}
                </dl>
              )}
              
              {data.regional_carriers.length > 0 && (
                <div className="border-t pt-3">
                  <h4 className="text-xs font-semibold text-gray-700 mb-2">Carrier Details</h4>
                  <div className="space-y-2">
                    {data.regional_carriers.map((carrier: any) => (
                      <div key={carrier.code} className="text-xs border-l-2 border-gray-300 pl-2">
                        <div className="font-medium">{carrier.name}</div>
                        {carrier.fetch_error ? (
                          <div className="text-red-600">Fetch failed: {carrier.fetch_error.substring(0, 50)}...</div>
                        ) : (
                          <>
                            {carrier.bonus ? (
                              <div className="text-gray-600">
                                💰 ${(carrier.bonus / 1000).toFixed(1)}k {carrier.bonus_type || 'bonus'}
                              </div>
                            ) : (
                              <div className="text-gray-500">No bonus posted</div>
                            )}
                            {carrier.dec_captain_bonus && (
                              <div className="text-gray-600">
                                💼 ${(carrier.dec_captain_bonus / 1000).toFixed(0)}k DEC Captain
                              </div>
                            )}
                            {carrier.minimums_text && (
                              <div className="text-gray-600">📋 {carrier.minimums_text}</div>
                            )}
                            {carrier.class_dates && carrier.class_dates.length > 0 && (
                              <div className="text-gray-600">📅 {carrier.class_dates[0]}</div>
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
          <section className="bg-white rounded-lg shadow-sm p-6">
            <h2 className="text-2xl font-bold mb-6">12-Month History</h2>
            <HistoryChart data={data.history_12m} />
          </section>
        )}
        
        {/* How It's Scored */}
        <section className="bg-white rounded-lg shadow-sm p-6">
          <h2 className="text-2xl font-bold mb-4">How It&apos;s Scored</h2>
          
          <div className="prose prose-sm max-w-none">
            <h3 className="text-lg font-semibold mt-4">Majors Gauge</h3>
            <p className="text-gray-700">
              Based on BTS Schedule P-1(a) full-time equivalent employees (all occupations, not pilots only) 
              and FRED series CES4348100001 (All Employees, Air Transportation). The score is a weighted 
              percentile vs trailing 10 years:
            </p>
            <ul className="text-gray-700 list-disc pl-5 space-y-1">
              <li>Year-over-year change: 15%</li>
              <li>3-month momentum: 30%</li>
              <li>FRED year-over-year: 15%</li>
              <li>FRED 3-month momentum: 40%</li>
            </ul>
            <p className="text-gray-700">
              Shut-down carriers (collapsed below 20% of peak) are excluded after the collapse.
            </p>
            
            <h3 className="text-lg font-semibold mt-4">Regionals Gauge</h3>
            <p className="text-gray-700">
              Based on posted hiring bonuses from regional airline recruiting pages. The score is the 
              expanding-window percentile of the median bonus across carriers. Bonuses are forward-filled 
              up to 6 months. Minimum 18 months of history required.
            </p>
            <p className="text-gray-700 text-sm italic mt-2">
              Note: Hiring minimums are shown in the table but not scored. The regional bonus index 
              from 2015-2023 is based on Wayback Machine snapshots (1-3 carriers). Live tracking includes 
              Endeavor, Envoy, Piedmont, Mesa, PSA, and Republic.
            </p>
            
            <h3 className="text-lg font-semibold mt-4">Zones</h3>
            <ul className="text-gray-700 list-disc pl-5 space-y-1">
              <li>0-19: Ice Cold</li>
              <li>20-39: Cold</li>
              <li>40-59: Neutral</li>
              <li>60-79: Warm</li>
              <li>80-100: Hot</li>
            </ul>
            
            <h3 className="text-lg font-semibold mt-4">What This Isn&apos;t</h3>
            <p className="text-gray-700">
              This is <strong>not</strong> a count of open positions or new-hire class dates. 
              BTS data is all employees (not pilots only) with a ~6-week lag. FRED is industry-wide 
              air transportation employment. Regional bonuses are what carriers post publicly, not 
              necessarily what every new hire receives.
            </p>
          </div>
        </section>
        
        {/* Sources */}
        <section className="bg-white rounded-lg shadow-sm p-6">
          <h2 className="text-2xl font-bold mb-4">Sources</h2>
          
          <div className="space-y-3">
            <div>
              <h3 className="font-semibold">BTS Schedule P-1(a)</h3>
              <p className="text-sm text-gray-700">
                Monthly carrier employment (EMPFTE). Public domain U.S. government data.
              </p>
              <p className="text-xs text-gray-600 mt-1">
                Latest: {data.bts_as_of} · <a href="https://www.transtats.bts.gov/DL_SelectFields.aspx?gnoyr_VQ=GEF" className="text-blue-600 hover:underline">Source</a>
              </p>
            </div>
            
            <div>
              <h3 className="font-semibold">FRED CES4348100001</h3>
              <p className="text-sm text-gray-700">
                All Employees, Air Transportation (thousands, seasonally adjusted).
              </p>
              <p className="text-xs text-gray-600 mt-1">
                Latest: {data.fred_as_of} · <a href="https://fred.stlouisfed.org/series/CES4348100001" className="text-blue-600 hover:underline">Source</a>
              </p>
            </div>
            
            <div>
              <h3 className="font-semibold">Regional Airline Recruiting Pages</h3>
              <p className="text-sm text-gray-700">
                Publicly posted hiring bonuses and minimums from: Endeavor Air, Envoy Air, Piedmont Airlines, 
                Mesa Airlines, PSA Airlines, Republic Airways.
              </p>
              <p className="text-xs text-gray-600 mt-1">
                Historical data (2015-2023) from Wayback Machine snapshots.
              </p>
              <p className="text-xs text-gray-600 mt-1">
                Not included: SkyWest (terms prohibit automated collection), FAPA (not yet granted permission).
              </p>
            </div>
          </div>
        </section>
        
        {/* Footer */}
        <footer className="border-t border-gray-200 pt-8 pb-12">
          <div className="bg-blue-50 rounded-lg p-6 mb-6">
            <h2 className="text-xl font-bold mb-2">Brought to you by Logifi</h2>
            <p className="text-gray-700 mb-3">
              See how close you are to your mins — free logbook at{' '}
              <a href="https://logifi.io" className="text-blue-600 hover:underline font-medium">
                logifi.io
              </a>
            </p>
          </div>
          
          <div className="text-sm text-gray-600 space-y-2">
            <p>
              <strong>Disclosure:</strong> The person who built this meter, Derek Farmer, flies for 
              Republic Airways. This page is information, not career advice. Data is provided as-is 
              from public sources.
            </p>
            <p className="text-xs">
              Methodology and source code:{' '}
              <a href="https://github.com/Logifi-LLC/V1Report" className="text-blue-600 hover:underline">
                GitHub
              </a>
            </p>
          </div>
        </footer>
      </div>
    </main>
  );
}
