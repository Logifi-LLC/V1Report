'use client';

import React, { useMemo, useState } from 'react';
import { HistoryRow } from '@/lib/types';

const PAGE_SIZE = 24;

interface HistoryTableProps {
  rows: HistoryRow[];
}

function fmt(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return '-';
  return value.toFixed(digits);
}

export default function HistoryTable({ rows }: HistoryTableProps) {
  const [open, setOpen] = useState(false);
  const [page, setPage] = useState(0);

  const newestFirst = useMemo(
    () => [...rows].sort((a, b) => b.date.localeCompare(a.date)),
    [rows]
  );

  const pageCount = Math.max(1, Math.ceil(newestFirst.length / PAGE_SIZE));
  const safePage = Math.min(page, pageCount - 1);
  const pageRows = newestFirst.slice(safePage * PAGE_SIZE, (safePage + 1) * PAGE_SIZE);

  if (!rows.length) {
    return null;
  }

  return (
    <section className="v1-card v1-enter" data-testid="all-data-section">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-4">
        <div>
          <h2 className="text-2xl font-bold text-ink">All data</h2>
          <p className="text-sm text-ink-muted mt-1">
            {newestFirst.length} months, newest first. The newest row matches the
            headline gauges. Older months omit Majors guidance and the Regionals
            bonus overlay (those inputs are not available historically).
          </p>
        </div>
        <a
          href="/data/history.csv"
          download
          className="inline-flex items-center justify-center rounded-lg border border-gray-800/50 bg-panel px-4 py-2 text-sm font-semibold text-v1 hover:border-v1-hover transition-colors"
          data-testid="history-csv-link"
        >
          Download CSV
        </a>
      </div>

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="rounded-lg border border-gray-800/50 bg-panel px-4 py-2 text-sm font-semibold text-ink-secondary hover:text-ink transition-colors"
        aria-expanded={open}
        data-testid="all-data-toggle"
      >
        {open ? 'Hide table' : 'Show table'}
      </button>

      {open && (
        <div className="mt-4 space-y-4">
          <div className="overflow-x-auto rounded-xl border border-gray-800/50">
            <table className="min-w-[720px] w-full text-sm text-left">
              <thead className="bg-panel text-ink-muted">
                <tr>
                  <th className="px-3 py-2 font-semibold">Month</th>
                  <th className="px-3 py-2 font-semibold">Majors</th>
                  <th className="px-3 py-2 font-semibold">Regionals</th>
                  <th className="px-3 py-2 font-semibold">BTS YoY %</th>
                  <th className="px-3 py-2 font-semibold">BTS 3m %</th>
                  <th className="px-3 py-2 font-semibold">FRED</th>
                  <th className="px-3 py-2 font-semibold">Reg YoY %</th>
                  <th className="px-3 py-2 font-semibold">As of</th>
                </tr>
              </thead>
              <tbody>
                {pageRows.map((row) => (
                  <tr key={row.date} className="border-t border-gray-800/50 text-ink-secondary">
                    <td className="px-3 py-2 text-ink whitespace-nowrap">{row.month}</td>
                    <td className="px-3 py-2">{fmt(row.majors)}</td>
                    <td className="px-3 py-2">{fmt(row.regionals)}</td>
                    <td className="px-3 py-2">{fmt(row.bts_majors_yoy_pct, 2)}</td>
                    <td className="px-3 py-2">{fmt(row.bts_majors_mom3_pct, 2)}</td>
                    <td className="px-3 py-2">{fmt(row.fred_ces4348100001, 1)}</td>
                    <td className="px-3 py-2">{fmt(row.regionals_yoy_pct, 2)}</td>
                    <td className="px-3 py-2 whitespace-nowrap">{row.data_as_of}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between gap-3 text-sm text-ink-muted">
            <span>
              Page {safePage + 1} of {pageCount}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={safePage === 0}
                onClick={() => setPage((p) => Math.max(0, p - 1))}
                className="rounded-lg border border-gray-800/50 px-3 py-1.5 font-semibold disabled:opacity-40 hover:text-ink transition-colors"
              >
                Prev
              </button>
              <button
                type="button"
                disabled={safePage >= pageCount - 1}
                onClick={() => setPage((p) => Math.min(pageCount - 1, p + 1))}
                className="rounded-lg border border-gray-800/50 px-3 py-1.5 font-semibold disabled:opacity-40 hover:text-ink transition-colors"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
