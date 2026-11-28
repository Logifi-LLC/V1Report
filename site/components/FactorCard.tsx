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
    high: 'bg-blue-100 text-blue-800',
    medium: 'bg-yellow-100 text-yellow-800',
    low: 'bg-gray-100 text-gray-700'
  };
  
  // Color for the score bar based on value
  const getScoreColor = (value: number) => {
    if (value < 20) return 'bg-blue-900';
    if (value < 40) return 'bg-blue-600';
    if (value < 60) return 'bg-gray-400';
    if (value < 80) return 'bg-yellow-500';
    return 'bg-red-600';
  };
  
  return (
    <div className="border rounded-lg p-4 bg-white hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="flex items-start justify-between mb-2">
        <div className="flex-1">
          <h4 className="font-semibold text-sm mb-1">
            {name}
            {experimental && (
              <span className="ml-2 text-xs font-normal text-orange-600 bg-orange-50 px-2 py-0.5 rounded">
                Experimental
              </span>
            )}
          </h4>
          <p className="text-xs text-gray-600">{description}</p>
        </div>
        <div className={`text-xs font-medium px-2 py-1 rounded ${impactColors[impact]}`}>
          {impactLabels[impact]} {weight}%
        </div>
      </div>
      
      {/* Score bar */}
      <div className="mt-3 mb-2">
        <div className="flex items-center justify-between mb-1">
          <span className="text-xs text-gray-500">Factor score</span>
          <span className="text-sm font-semibold">{Math.round(score)}</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className={`h-2 rounded-full transition-all ${getScoreColor(score)}`}
            style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
          />
        </div>
      </div>
      
      {/* Data source */}
      <div className="mt-2 text-xs text-gray-500">
        {dataSource} • as of {asOf}
      </div>
    </div>
  );
}
