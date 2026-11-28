import type { Metadata } from 'next';
import { MAJORS_SCORING, REGIONALS_SCORING, ZONES } from '@/lib/scoringCopy';

export const metadata: Metadata = {
  title: 'Methodology - V1 Report',
  description:
    'How V1 Report scores Majors and Regionals pilot hiring from public BTS, FRED, T-100, and regional recruiting data.',
};

export default function MethodologyPage() {
  const dataAsOf =
    'BTS factors 2026-09; FRED factors 2026-10 (each factor uses its own latest month; FRED typically BTS+1).';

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
              Public data, fixed baselines where noted, no scrape of barred sources.
            </p>
            <p className="text-xs text-ink-muted mt-2">Data as of: {dataAsOf}</p>
          </div>
          <div className="text-sm shrink-0">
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
      </header>

      <div className="max-w-3xl mx-auto px-4 py-10 lg:py-14 space-y-10">
        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Majors</h2>
          <p className="text-sm text-ink-secondary">{MAJORS_SCORING.headline}</p>
          <p className="text-sm text-ink-secondary">{MAJORS_SCORING.weightsActive}</p>
          <ul className="text-sm text-ink-secondary list-disc pl-5 space-y-1">
            {MAJORS_SCORING.bulletsActive.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
          <p className="text-sm text-ink-muted">{MAJORS_SCORING.guidanceDetail}</p>
          <p className="text-sm text-ink-muted">
            Hire inputs carry a source type (official, union, recruiter). Forum figures are never
            scored. Part B history uses ALPA annual totals when monthly hire counts are unavailable.
          </p>
        </section>

        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Regionals</h2>
          <p className="text-sm text-ink-secondary">{REGIONALS_SCORING.headline}</p>
          <ul className="text-sm text-ink-secondary list-disc pl-5 space-y-1">
            {REGIONALS_SCORING.bullets.map((b) => (
              <li key={b}>{b}</li>
            ))}
          </ul>
          <p className="text-sm text-ink-muted">{REGIONALS_SCORING.detail}</p>
        </section>

        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Update frequency</h2>
          <p className="text-sm text-ink-secondary">
            The pipeline runs weekly. Approval email goes out only when something
            materially changed (gauge score, new BTS/FRED month, hiring-pace hire
            count, or regional bonus/minimum/class date). If nothing changed, the
            checked-as-of timestamp refreshes automatically with no email.
          </p>
          <p className="text-sm text-ink-muted">
            BTS and FRED are monthly releases, so the Majors employment trend
            normally only moves when a new month lands. Source-break alerts always
            email, whether or not readings changed.
          </p>
        </section>

        <section className="v1-card v1-enter space-y-4">
          <h2 className="text-xl font-bold text-ink">Zones</h2>
          <ul className="text-sm text-ink-secondary list-disc pl-5 space-y-1">
            {ZONES.map((z) => (
              <li key={z}>{z}</li>
            ))}
          </ul>
          <p className="text-sm text-ink-muted">
            This is not a count of open seats or class dates. Majors employment trend is judged
            against a fixed 1990-2019 baseline; hiring pace against ALPA annual totals. Contact:
            info@logifi.io
          </p>
          <p className="text-sm text-ink-muted">
            Historical scores are recomputed with today&apos;s method. The newest
            month matches the headline gauges. Majors Part B history uses ALPA
            annual totals where monthly hire counts are unavailable. Regionals
            older months use the base series only when live bonus posts are not
            available as a continuous historical series.
          </p>
        </section>

        <footer className="border-t border-gray-800/50 pt-8 pb-12 text-sm text-ink-muted">
          <p>
            <a href="/" className="text-v1 hover:underline">
              Back to V1 Report
            </a>
            {' '}· Source code:{' '}
            <a
              href="https://github.com/Logifi-LLC/V1Report"
              target="_blank"
              rel="noopener noreferrer"
              className="text-v1 hover:underline"
            >
              GitHub
            </a>
            {' '}(public access pending Derek&apos;s decision)
          </p>
        </footer>
      </div>
    </main>
  );
}
