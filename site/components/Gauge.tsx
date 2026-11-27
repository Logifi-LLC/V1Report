'use client';

import React from 'react';
import { GaugeReading, getZoneColor, getZoneLabel } from '@/lib/types';

interface GaugeProps {
  title: string;
  reading: GaugeReading;
  size?: number;
}

export default function Gauge({ title, reading, size = 240 }: GaugeProps) {
  const { score, zone } = reading;
  
  // Handle insufficient data case
  const isInsufficientData = score === null || score === undefined;
  
  // Calculate needle angle: middle position for insufficient data
  const angle = isInsufficientData ? 90 : (score / 100) * 180; // 0° to 180° from left
  
  const color = isInsufficientData ? '#9ca3af' : getZoneColor(zone);
  const label = isInsufficientData ? 'Insufficient Data' : getZoneLabel(zone);
  
  return (
    <div className="flex flex-col items-center">
      <h2 className="text-2xl font-bold mb-4 text-center">{title}</h2>
      
      <div className="relative" style={{ width: size, height: size / 2 + 40 }}>
        {/* SVG gauge */}
        <svg
          viewBox="0 0 200 120"
          className="w-full h-auto"
        >
          {/* Background arc zones */}
          <defs>
            <linearGradient id={`gauge-gradient-${title}`} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#1e3a8a" />
              <stop offset="20%" stopColor="#3b82f6" />
              <stop offset="40%" stopColor="#94a3b8" />
              <stop offset="60%" stopColor="#94a3b8" />
              <stop offset="80%" stopColor="#f59e0b" />
              <stop offset="100%" stopColor="#dc2626" />
            </linearGradient>
          </defs>
          
          {/* Arc path */}
          <path
            d="M 20 100 A 80 80 0 0 1 180 100"
            fill="none"
            stroke={isInsufficientData ? '#d1d5db' : `url(#gauge-gradient-${title})`}
            strokeWidth="20"
            strokeLinecap="round"
          />
          
          {/* Zone markers */}
          <circle cx="20" cy="100" r="2" fill="#1e3a8a" />
          <circle cx="52" cy="62" r="2" fill="#3b82f6" />
          <circle cx="100" cy="40" r="2" fill="#94a3b8" />
          <circle cx="148" cy="62" r="2" fill="#f59e0b" />
          <circle cx="180" cy="100" r="2" fill="#dc2626" />
          
          {/* Needle */}
          {!isInsufficientData && (
            <g transform={`rotate(${angle} 100 100)`}>
              <line
                x1="100"
                y1="100"
                x2="100"
                y2="30"
                stroke="#374151"
                strokeWidth="3"
                strokeLinecap="round"
              />
              <circle cx="100" cy="100" r="6" fill="#374151" />
            </g>
          )}
          {isInsufficientData && (
            <circle cx="100" cy="100" r="6" fill="#9ca3af" />
          )}
          
          {/* Zone labels */}
          <text x="20" y="115" fontSize="8" fill="#6b7280" textAnchor="middle">0</text>
          <text x="52" y="58" fontSize="8" fill="#6b7280" textAnchor="middle">20</text>
          <text x="100" y="35" fontSize="8" fill="#6b7280" textAnchor="middle">50</text>
          <text x="148" y="58" fontSize="8" fill="#6b7280" textAnchor="middle">80</text>
          <text x="180" y="115" fontSize="8" fill="#6b7280" textAnchor="middle">100</text>
        </svg>
        
        {/* Score and zone label */}
        <div className="absolute bottom-0 left-0 right-0 text-center">
          {isInsufficientData ? (
            <>
              <div className="text-3xl font-bold text-gray-500">—</div>
              <div className="text-sm font-semibold mt-1 text-gray-600">
                Insufficient Data
              </div>
            </>
          ) : (
            <>
              <div className="text-5xl font-bold" style={{ color }}>
                {Math.round(score)}
              </div>
              <div className="text-lg font-semibold mt-1" style={{ color }}>
                {label}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
