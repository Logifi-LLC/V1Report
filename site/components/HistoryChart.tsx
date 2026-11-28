'use client';

import React, { useMemo, useState } from 'react';
import { HistoryDataPoint } from '@/lib/types';
import { formatMonthLabelUTC, parseYearMonthUTC } from '@/lib/dates';

export type HistoryRange = '12M' | '5Y' | 'All';

interface HistoryChartProps {
  data: HistoryDataPoint[];
  defaultRange?: HistoryRange;
}

/** Slice by count from the end so filtering is timezone-safe. */
function filterByRange(data: HistoryDataPoint[], range: HistoryRange): HistoryDataPoint[] {
  if (!data.length || range === 'All') return data;
  const monthsBack = range === '12M' ? 12 : 60;
  return data.slice(-monthsBack);
}

function formatAxisLabel(dateStr: string, range: HistoryRange): string {
  if (range !== 'All') return formatMonthLabelUTC(dateStr);
  const d = parseYearMonthUTC(dateStr);
  if (!d) return dateStr;
  return d.toLocaleDateString('en-US', {
    year: '2-digit',
    timeZone: 'UTC',
  });
}

export default function HistoryChart({ data, defaultRange = '12M' }: HistoryChartProps) {
  const [range, setRange] = useState<HistoryRange>(defaultRange);

  const filtered = useMemo(() => filterByRange(data || [], range), [data, range]);

  const labels = useMemo(
    () => filtered.map((d) => formatAxisLabel(d.date, range)),
    [filtered, range]
  );

  if (!data || data.length === 0) {
    return <div className="text-ink-muted">No history data available</div>;
  }

  // Wider aspect on narrow screens: taller viewBox so axis text stays readable
  const width = 800;
  const height = 340;
  const padding = { top: 28, right: 24, bottom: 56, left: 56 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;

  const n = Math.max(1, filtered.length - 1);
  const xScale = (i: number) => padding.left + (i / n) * chartWidth;
  const yScale = (value: number) =>
    padding.top + chartHeight - (value / 100) * chartHeight;

  const majorsSegments: string[] = [];
  let majorsSeg: string[] = [];
  filtered.forEach((d, i) => {
    if (d.majors !== null && d.majors !== undefined) {
      const command = majorsSeg.length === 0 ? 'M' : 'L';
      majorsSeg.push(`${command} ${xScale(i)} ${yScale(d.majors)}`);
    } else if (majorsSeg.length > 0) {
      majorsSegments.push(majorsSeg.join(' '));
      majorsSeg = [];
    }
  });
  if (majorsSeg.length > 0) majorsSegments.push(majorsSeg.join(' '));

  const regionalsSegments: string[] = [];
  let currentSegment: string[] = [];
  filtered.forEach((d, i) => {
    if (d.regionals !== null && d.regionals !== undefined) {
      const command = currentSegment.length === 0 ? 'M' : 'L';
      currentSegment.push(`${command} ${xScale(i)} ${yScale(d.regionals)}`);
    } else if (currentSegment.length > 0) {
      regionalsSegments.push(currentSegment.join(' '));
      currentSegment = [];
    }
  });
  if (currentSegment.length > 0) {
    regionalsSegments.push(currentSegment.join(' '));
  }

  const labelStep = range === 'All' ? 24 : range === '5Y' ? 6 : 2;
  const showDots = filtered.length <= 24;
  const ranges: HistoryRange[] = ['12M', '5Y', 'All'];

  return (
    <div className="w-full space-y-4">
      <div
        className="inline-flex rounded-lg border border-gray-800/50 bg-panel p-1"
        role="group"
        aria-label="History range"
      >
        {ranges.map((r) => (
          <button
            key={r}
            type="button"
            data-range={r}
            onClick={() => setRange(r)}
            className={`rounded-lg px-3 py-1.5 text-sm font-semibold transition-colors ${
              range === r ? 'bg-v1 text-page' : 'text-ink-secondary hover:text-ink'
            }`}
            aria-pressed={range === r}
          >
            {r}
          </button>
        ))}
      </div>

      <div className="w-full min-h-[220px] sm:min-h-[280px] overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto"
          role="img"
          aria-label="Majors and Regionals score history"
          data-range-active={range}
          style={{ minHeight: 220 }}
        >
          {[0, 25, 50, 75, 100].map((value) => (
            <g key={value}>
              <line
                x1={padding.left}
                y1={yScale(value)}
                x2={width - padding.right}
                y2={yScale(value)}
                stroke="#1f2937"
                strokeWidth="1"
              />
              <text
                x={padding.left - 10}
                y={yScale(value) + 4}
                fill="#9ca3af"
                textAnchor="end"
                style={{ fontSize: '13px' }}
              >
                {value}
              </text>
            </g>
          ))}

          <line
            x1={padding.left}
            y1={yScale(50)}
            x2={width - padding.right}
            y2={yScale(50)}
            stroke="#4b5563"
            strokeWidth="2"
            strokeDasharray="4"
          />

          {majorsSegments.map((segment, idx) => (
            <path
              key={`m-${idx}`}
              d={segment}
              fill="none"
              stroke="#14b8a6"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          ))}

          {regionalsSegments.map((segment, idx) => (
            <path
              key={`r-${idx}`}
              d={segment}
              fill="none"
              stroke="#f59e0b"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          ))}

          {showDots &&
            filtered.map((d, i) => (
              <g key={i}>
                {d.majors !== null && d.majors !== undefined && (
                  <circle cx={xScale(i)} cy={yScale(d.majors)} r="4" fill="#14b8a6" />
                )}
                {d.regionals !== null && d.regionals !== undefined && (
                  <circle cx={xScale(i)} cy={yScale(d.regionals)} r="4" fill="#f59e0b" />
                )}
              </g>
            ))}

          {filtered.map((d, i) => {
            if (i % labelStep === 0 || i === filtered.length - 1) {
              return (
                <text
                  key={`lbl-${i}`}
                  data-testid={
                    i === 0
                      ? 'chart-label-first'
                      : i === filtered.length - 1
                        ? 'chart-label-last'
                        : undefined
                  }
                  x={xScale(i)}
                  y={height - padding.bottom + 22}
                  fill="#d1d5dc"
                  textAnchor="middle"
                  style={{ fontSize: '13px' }}
                >
                  {labels[i]}
                </text>
              );
            }
            return null;
          })}

          <g transform={`translate(${width - padding.right - 160}, ${padding.top})`}>
            <line x1="0" y1="0" x2="28" y2="0" stroke="#14b8a6" strokeWidth="3" />
            <text x="34" y="4" fill="#e5e7eb" style={{ fontSize: '13px' }}>
              Majors
            </text>
            <line x1="0" y1="22" x2="28" y2="22" stroke="#f59e0b" strokeWidth="3" />
            <text x="34" y="26" fill="#e5e7eb" style={{ fontSize: '13px' }}>
              Regionals
            </text>
          </g>
        </svg>
      </div>
    </div>
  );
}
