'use client';

import React, { useMemo } from 'react';
import { HistoryDataPoint } from '@/lib/types';
import { formatMonthLabelUTC } from '@/lib/dates';

interface HistoryChartProps {
  data: HistoryDataPoint[];
}

export default function HistoryChart({ data }: HistoryChartProps) {
  const labels = useMemo(
    () => (data || []).map((d) => formatMonthLabelUTC(d.date)),
    [data]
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

  const xScale = (i: number) =>
    padding.left + (i / Math.max(1, data.length - 1)) * chartWidth;
  const yScale = (value: number) =>
    padding.top + chartHeight - (value / 100) * chartHeight;

  const majorsPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.majors)}`)
    .join(' ');

  const regionalsSegments: string[] = [];
  let currentSegment: string[] = [];

  data.forEach((d, i) => {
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

  // Fixed px font sizes via non-scaling-stroke / explicit sizes independent of CSS shrink:
  // wrap SVG in a min-height container so mobile does not crush text below readability.
  return (
    <div className="w-full">
      <div className="w-full min-h-[220px] sm:min-h-[280px] overflow-x-auto">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto"
          role="img"
          aria-label="12-month majors and regionals score history"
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

          <path
            d={majorsPath}
            fill="none"
            stroke="#14b8a6"
            strokeWidth="3"
            strokeLinecap="round"
            strokeLinejoin="round"
          />

          {regionalsSegments.map((segment, idx) => (
            <path
              key={idx}
              d={segment}
              fill="none"
              stroke="#f59e0b"
              strokeWidth="3"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          ))}

          {data.map((d, i) => (
            <g key={i}>
              <circle cx={xScale(i)} cy={yScale(d.majors)} r="4" fill="#14b8a6" />
              {d.regionals !== null && d.regionals !== undefined && (
                <circle cx={xScale(i)} cy={yScale(d.regionals)} r="4" fill="#f59e0b" />
              )}
            </g>
          ))}

          {data.map((d, i) => {
            if (i % 2 === 0 || i === data.length - 1) {
              return (
                <text
                  key={`lbl-${i}`}
                  data-testid={i === 0 ? 'chart-label-first' : i === data.length - 1 ? 'chart-label-last' : undefined}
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
