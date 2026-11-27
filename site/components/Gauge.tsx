'use client';

import React from 'react';
import { GaugeReading, getZoneColor, getZoneLabel } from '@/lib/types';

interface GaugeProps {
  title: string;
  reading: GaugeReading;
  size?: number;
}

export default function Gauge({ title, reading, size = 280 }: GaugeProps) {
  const { score, zone } = reading;
  
  // Handle insufficient data case
  const isInsufficientData = score === null || score === undefined;
  
  // Fix needle angle calculation:
  // Score 0 = -90° (left), Score 50 = 0° (up), Score 100 = +90° (right)
  // The needle starts vertical (pointing up) at rotation 0°
  // We need: 0 score → -90°, 50 score → 0°, 100 score → +90°
  const needleAngle = isInsufficientData ? 0 : ((score / 100) * 180) - 90;
  
  // Unit test the angle calculation
  // score=0: (0/100)*180-90 = -90° ✓ (left)
  // score=17: (17/100)*180-90 = -59.4° ✓ (left of center)
  // score=50: (50/100)*180-90 = 0° ✓ (straight up)
  // score=83: (83/100)*180-90 = 59.4° ✓ (right of center)
  // score=100: (100/100)*180-90 = 90° ✓ (right)
  
  const color = isInsufficientData ? '#9ca3af' : getZoneColor(zone);
  const label = isInsufficientData ? 'Insufficient Data' : getZoneLabel(zone);
  
  return (
    <div className="flex flex-col items-center">
      <h2 className="text-2xl font-bold mb-4 text-center text-gray-800 dark:text-gray-100">
        {title}
      </h2>
      
      <div className="relative" style={{ width: size, height: size / 2 + 60 }}>
        {/* SVG gauge - Premium Fear & Greed style */}
        <svg
          viewBox="0 0 200 130"
          className="w-full h-auto"
          style={{ filter: 'drop-shadow(0 2px 8px rgba(0,0,0,0.1))' }}
        >
          <defs>
            {/* Smooth gradient: Blue → Teal → Amber → Red */}
            <linearGradient id={`premium-gradient-${title}`} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#1e3a8a" />      {/* Ice Cold - Deep Blue */}
              <stop offset="10%" stopColor="#0891b2" />     {/* Cold - Cyan */}
              <stop offset="25%" stopColor="#06b6d4" />     {/* Cold-Neutral - Teal */}
              <stop offset="50%" stopColor="#64748b" />     {/* Neutral - Slate */}
              <stop offset="75%" stopColor="#f59e0b" />     {/* Warm - Amber */}
              <stop offset="90%" stopColor="#f97316" />     {/* Warm-Hot - Orange */}
              <stop offset="100%" stopColor="#dc2626" />    {/* Hot - Red */}
            </linearGradient>
            
            {/* Needle gradient for depth */}
            <linearGradient id={`needle-gradient-${title}`} x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#1f2937" />
              <stop offset="100%" stopColor="#374151" />
            </linearGradient>
            
            {/* Glow for active needle */}
            <filter id={`glow-${title}`}>
              <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
              <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>
          </defs>
          
          {/* Background arc track (subtle) */}
          <path
            d="M 15 105 A 85 85 0 0 1 185 105"
            fill="none"
            stroke="#e5e7eb"
            strokeWidth="24"
            strokeLinecap="round"
            opacity="0.3"
          />
          
          {/* Main gradient arc */}
          <path
            d="M 15 105 A 85 85 0 0 1 185 105"
            fill="none"
            stroke={isInsufficientData ? '#d1d5db' : `url(#premium-gradient-${title})`}
            strokeWidth="20"
            strokeLinecap="round"
            opacity={isInsufficientData ? 0.5 : 1}
          />
          
          {/* Subtle tick marks at zone boundaries */}
          {[0, 20, 40, 60, 80, 100].map((tickScore) => {
            const tickAngle = ((tickScore / 100) * 180) - 90;
            const tickRad = (tickAngle * Math.PI) / 180;
            const innerR = 70;
            const outerR = 85;
            const cx = 100;
            const cy = 105;
            const x1 = cx + innerR * Math.cos(tickRad);
            const y1 = cy + innerR * Math.sin(tickRad);
            const x2 = cx + outerR * Math.cos(tickRad);
            const y2 = cy + outerR * Math.sin(tickRad);
            
            return (
              <line
                key={tickScore}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#94a3b8"
                strokeWidth="2"
                opacity="0.6"
              />
            );
          })}
          
          {/* Zone labels */}
          <text x="15" y="122" fontSize="9" fill="#1e3a8a" textAnchor="start" fontWeight="600">
            Ice Cold
          </text>
          <text x="47" y="65" fontSize="9" fill="#0891b2" textAnchor="middle" fontWeight="600">
            Cold
          </text>
          <text x="100" y="38" fontSize="9" fill="#64748b" textAnchor="middle" fontWeight="600">
            Neutral
          </text>
          <text x="153" y="65" fontSize="9" fill="#f59e0b" textAnchor="middle" fontWeight="600">
            Warm
          </text>
          <text x="185" y="122" fontSize="9" fill="#dc2626" textAnchor="end" fontWeight="600">
            Hot
          </text>
          
          {/* Premium needle with shadow */}
          {!isInsufficientData && (
            <g transform={`rotate(${needleAngle} 100 105)`} filter={`url(#glow-${title})`}>
              {/* Needle shadow */}
              <path
                d="M 97 105 L 100 32 L 103 105 Z"
                fill="#000000"
                opacity="0.15"
                transform="translate(2, 2)"
              />
              {/* Needle body */}
              <path
                d="M 97 105 L 100 32 L 103 105 Z"
                fill={`url(#needle-gradient-${title})`}
                stroke="#1f2937"
                strokeWidth="1"
              />
              {/* Needle hub (outer ring) */}
              <circle cx="100" cy="105" r="10" fill="#1f2937" stroke="#374151" strokeWidth="2" />
              {/* Needle hub (inner circle) */}
              <circle cx="100" cy="105" r="6" fill={color} stroke="#ffffff" strokeWidth="1" />
            </g>
          )}
          
          {/* Insufficient data indicator */}
          {isInsufficientData && (
            <circle cx="100" cy="105" r="8" fill="#9ca3af" opacity="0.6" />
          )}
        </svg>
        
        {/* Big score number and zone label */}
        <div className="absolute bottom-0 left-0 right-0 text-center pb-2">
          {isInsufficientData ? (
            <>
              <div className="text-4xl font-bold text-gray-400">—</div>
              <div className="text-sm font-semibold mt-1 text-gray-500 uppercase tracking-wide">
                Insufficient Data
              </div>
            </>
          ) : (
            <>
              <div 
                className="text-6xl font-bold tabular-nums"
                style={{ 
                  color,
                  textShadow: '0 2px 4px rgba(0,0,0,0.1)'
                }}
              >
                {Math.round(score)}
              </div>
              <div 
                className="text-base font-bold mt-1 uppercase tracking-wider"
                style={{ color }}
              >
                {label}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
