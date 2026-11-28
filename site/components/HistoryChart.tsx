'use client';

import React from 'react';
import { HistoryDataPoint } from '@/lib/types';

interface HistoryChartProps {
  data: HistoryDataPoint[];
}

export default function HistoryChart({ data }: HistoryChartProps) {
  if (!data || data.length === 0) {
    return <div className="text-ink-muted">No history data available</div>;
  }
  
  // Chart dimensions
  const width = 800;
  const height = 300;
  const padding = { top: 20, right: 20, bottom: 40, left: 50 };
  const chartWidth = width - padding.left - padding.right;
  const chartHeight = height - padding.top - padding.bottom;
  
  // Scale functions
  const xScale = (i: number) => padding.left + (i / (data.length - 1)) * chartWidth;
  const yScale = (value: number) => padding.top + chartHeight - (value / 100) * chartHeight;
  
  // Create path for majors (always has data)
  const majorsPath = data
    .map((d, i) => `${i === 0 ? 'M' : 'L'} ${xScale(i)} ${yScale(d.majors)}`)
    .join(' ');
  
  // Create path for regionals with null handling (gaps in the line)
  const regionalsSegments: string[] = [];
  let currentSegment: string[] = [];
  
  data.forEach((d, i) => {
    if (d.regionals !== null && d.regionals !== undefined) {
      const command = currentSegment.length === 0 ? 'M' : 'L';
      currentSegment.push(`${command} ${xScale(i)} ${yScale(d.regionals)}`);
    } else {
      if (currentSegment.length > 0) {
        regionalsSegments.push(currentSegment.join(' '));
        currentSegment = [];
      }
    }
  });
  
  if (currentSegment.length > 0) {
    regionalsSegments.push(currentSegment.join(' '));
  }
  
  // Format month labels (show every 2nd month)
  const formatMonth = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', { month: 'short', year: '2-digit' });
  };
  
  return (
    <div className="w-full overflow-x-auto">
      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto">
        {/* Grid lines */}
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
              fontSize="12"
              fill="#9ca3af"
              textAnchor="end"
            >
              {value}
            </text>
          </g>
        ))}
        
        {/* 50 line (highlighted) */}
        <line
          x1={padding.left}
          y1={yScale(50)}
          x2={width - padding.right}
          y2={yScale(50)}
          stroke="#4b5563"
          strokeWidth="2"
          strokeDasharray="4"
        />
        
        {/* Majors line - instrument teal (V1 primary), not Logifi blue */}
        <path
          d={majorsPath}
          fill="none"
          stroke="#14b8a6"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        
        {/* Regionals line segments (with gaps for null) */}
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
        
        {/* Data points */}
        {data.map((d, i) => (
          <g key={i}>
            <circle cx={xScale(i)} cy={yScale(d.majors)} r="4" fill="#14b8a6" />
            {d.regionals !== null && d.regionals !== undefined && (
              <circle cx={xScale(i)} cy={yScale(d.regionals)} r="4" fill="#f59e0b" />
            )}
          </g>
        ))}
        
        {/* X-axis labels (every 2nd month) */}
        {data.map((d, i) => {
          if (i % 2 === 0 || i === data.length - 1) {
            return (
              <text
                key={i}
                x={xScale(i)}
                y={height - padding.bottom + 20}
                fontSize="11"
                fill="#9ca3af"
                textAnchor="middle"
              >
                {formatMonth(d.date)}
              </text>
            );
          }
          return null;
        })}
        
        {/* Legend */}
        <g transform={`translate(${width - padding.right - 150}, ${padding.top})`}>
          <line x1="0" y1="0" x2="30" y2="0" stroke="#14b8a6" strokeWidth="3" />
          <text x="35" y="4" fontSize="12" fill="#d1d5dc">Majors</text>
          
          <line x1="0" y1="20" x2="30" y2="20" stroke="#f59e0b" strokeWidth="3" />
          <text x="35" y="24" fontSize="12" fill="#d1d5dc">Regionals</text>
        </g>
      </svg>
    </div>
  );
}
