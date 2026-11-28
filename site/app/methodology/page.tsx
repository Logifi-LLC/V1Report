import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Methodology - V1 Report',
  description:
    'How V1 Report scores Majors and Regionals pilot hiring from public BTS, FRED, T-100, and regional recruiting data.',
};

export default function MethodologyPage() {
  return (
    <main className="min-h-screen bg-page text-ink">
      <header className="border-b border-gray-800/50 bg-card">
        <div className="max-w-3xl mx-auto px-4 py-6 flex justify-between items-start gap-4">
          <div className="v1-enter">
            <p className="text-sm text-ink-muted mb-2">
              <a href="/" className="text-v1 hover:underline">
                V1 Report
              </a>
            </p>
            <h1 className="text-3xl font-bold text-ink">Methodology</h1>
            <p className="text-ink-secondary mt-2">
              Public data, trailing percentiles, no scrape of barred sources.
            </p>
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
      </header>

      <div className="max-w-3xl mx-auto px-4 py-10 lg:py-14 space-y-10">
        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Majors</h2>
          <p className="text-sm text-ink-secondary">
            BTS Schedule P-1(a) EMPFTE and FRED CES4348100001, scored as trailing 10-year percentiles.
            Momentum weights scale to 90% when a capacity baseline is active (BTS YoY 13.5%, BTS 3-mo 27%,
            FRED YoY 13.5%, FRED 3-mo 36%). A 10% forward capacity guidance component uses approved SEC
            8-K EX-99 quotes scored against BTS T-100 Domestic Segment ASM growth.
          </p>
          <p className="text-sm text-ink-muted">
            Guidance activates with at least 12 complete baseline quarters and at least 3 carriers with
            approved guidance; otherwise momentum renormalizes to 100%.
          </p>
        </section>

        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Regionals</h2>
          <p className="text-sm text-ink-secondary">
            A 17-carrier BTS regional panel with constant-panel YoY / 3-mo momentum (30% / 70%) plus a
            bonus overlay from publicly posted recruiting pages. Live tracking covers Endeavor, Envoy,
            Piedmont, Mesa, PSA, Republic, and Air Wisconsin. SkyWest and FAPA are excluded by terms.
          </p>
        </section>

        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Zones</h2>
          <ul className="text-sm text-ink-secondary list-disc pl-5 space-y-1">
            <li>0-19: Ice Cold</li>
            <li>20-39: Cold</li>
            <li>40-59: Neutral</li>
            <li>60-79: Warm</li>
            <li>80-100: Hot</li>
          </ul>
          <p className="text-sm text-ink-muted">
            This is not a count of open seats or class dates. Readings show where recent public data
            sits versus the past decade.
          </p>
        </section>

        <section className="v1-card v1-enter">
          <p className="text-sm text-ink-secondary">
            V1 Report is built by Derek Farmer, a Republic Airways pilot.
          </p>
        </section>

        <footer className="border-t border-gray-800/50 pt-8 pb-12 text-sm text-ink-muted">
          <p>
            <a href="/" className="text-v1 hover:underline">
              Back to V1 Report
            </a>
            {' '}· Source:{' '}
            <a
              href="https://github.com/Logifi-LLC/V1Report"
              target="_blank"
              rel="noopener noreferrer"
              className="text-v1 hover:underline"
            >
              GitHub
            </a>
          </p>
        </footer>
      </div>
    </main>
  );
}
