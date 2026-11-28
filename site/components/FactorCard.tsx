'use client';

import React from 'react';

interface FactorCardProps {
  name: string;
  description: string;
  score: number;
  weight: number;
  impact: 'high' | 'medium' | 'low';
  dataSource: string;
  asOf: string;
  experimental?: boolean;
}

export default function FactorCard({
  name,
  description,
  score,
  weight,
  impact,
  dataSource,
  asOf,
  experimental = false
}: FactorCardProps) {
  const impactLabels = {
    high: 'High impact',
    medium: 'Medium impact',
    low: 'Low impact'
  };
  
  const impactColors = {
    high: 'bg-v1/20 text-v1',
    medium: 'bg-warm/20 text-warm',
    low: 'bg-gray-800/60 text-ink-muted'
  };
  
  // Color for the score bar based on value
  const getScoreColor = (value: number) => {
    if (value < 20) return 'bg-ice-cold';
    if (value < 40) return 'bg-cold';
    if (value < 60) return 'bg-neutral';
    if (value < 80) return 'bg-warm';
    return 'bg-hot';
  };
  
  return (
    <div className="rounded-xl border border-gray-800/50 bg-panel p-4 transition-colors hover:border-v1-hover">
      {/* Header */}
      <div className="flex items-start justify-between mb-2 gap-2">
        <div className="flex-1 min-w-0">
          <h4 className="font-bold text-sm mb-1 text-ink">
            {name}
            {experimental && (
              <span className="v1-chip ml-2 font-semibold text-warm bg-warm/15">
                Experimental
              </span>
            )}
          </h4>
          <p className="text-xs text-ink-muted">{description}</p>
        </div>
        <div className={`v1-chip shrink-0 ${impactColors[impact]}`}>
          {impactLabels[impact]} {weight}%
        </div>
      </div>
      
      {/* Score bar */}
      <div className="mt-3 mb-2">
        <div className="flex items-center justify-between mb-1">
          <span className="text-xs text-ink-muted">Factor score</span>
          <span className="text-sm font-semibold text-ink">{Math.round(score)}</span>
        </div>
        <div className="w-full bg-gray-800/80 rounded-lg h-2">
          <div
            className={`h-2 rounded-lg transition-all ${getScoreColor(score)}`}
            style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
          />
        </div>
      </div>
      
      {/* Data source */}
      <div className="mt-2 text-xs text-ink-muted">
        {dataSource} · as of {asOf}
      </div>
    </div>
  );
}
