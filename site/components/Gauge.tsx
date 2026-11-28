'use client';

import React from 'react';
import { GaugeReading, getZoneColor, getZoneLabel, getZoneTextColor } from '@/lib/types';

interface GaugeProps {
  title: string;
  reading: GaugeReading;
  size?: number;
}

export default function Gauge({ title, reading, size = 280 }: GaugeProps) {
  const { score, zone } = reading;
  
  // Handle insufficient data case
  const isInsufficientData = score === null || score === undefined;
  
  // Needle angle calculation:
  // Score 0 = -90° (left), Score 50 = 0° (up), Score 100 = +90° (right)
  const needleAngle = isInsufficientData ? 0 : ((score / 100) * 180) - 90;
  
  const color = isInsufficientData ? '#9ca3af' : getZoneColor(zone);
  const textColor = isInsufficientData ? '#9ca3af' : getZoneTextColor(zone);
  const label = isInsufficientData ? 'Insufficient Data' : getZoneLabel(zone);
  
  // Create unique IDs for this gauge instance to avoid gradient collision
  const uniqueId = `gauge-${title.replace(/[^a-zA-Z0-9]/g, '-')}`;
  const gradientId = `premium-gradient-${uniqueId}`;
  const needleGradientId = `needle-gradient-${uniqueId}`;
  const glowId = `glow-${uniqueId}`;
  
  // Calculate zone label positions at angular midpoints
  // IMPORTANT: In SVG, 0° is pointing RIGHT (3 o'clock), not UP
  // We need to subtract 90° to make 0° point UP (12 o'clock)
  // Ice Cold: 0-20 → midpoint 10 → needle angle -72° → SVG angle -72° - 90° = -162°
  // Cold: 20-40 → midpoint 30 → needle angle -36° → SVG angle -36° - 90° = -126°
  // Neutral: 40-60 → midpoint 50 → needle angle 0° → SVG angle 0° - 90° = -90°
  // Warm: 60-80 → midpoint 70 → needle angle +36° → SVG angle +36° - 90° = -54°
  // Hot: 80-100 → midpoint 90 → needle angle +72° → SVG angle +72° - 90° = -18°
  // Label fills are lightened for dark page bg; arc gradient stops stay unchanged
  const zoneLabelPositions = [
    { score: 10, needleAngle: -72, label: 'Ice Cold', color: '#60a5fa', anchor: 'end' as const },
    { score: 30, needleAngle: -36, label: 'Cold', color: '#22d3ee', anchor: 'end' as const },
    { score: 50, needleAngle: 0, label: 'Neutral', color: '#94a3b8', anchor: 'middle' as const },
    { score: 70, needleAngle: 36, label: 'Warm', color: '#fbbf24', anchor: 'start' as const },
    { score: 90, needleAngle: 72, label: 'Hot', color: '#f87171', anchor: 'start' as const },
  ].map(({ score, needleAngle, label, color, anchor }) => {
    // Convert needle angle to SVG angle (subtract 90° because SVG 0° is right, not up)
    const svgAngle = needleAngle - 90;
    const rad = (svgAngle * Math.PI) / 180;
    const r = 112; // Label radius pushed further out
    const cx = 135; // Centered in viewBox 270 (270/2 = 135)
    const cy = 125; // Shifted down in taller viewBox 200
    const x = cx + r * Math.cos(rad);
    const y = cy + r * Math.sin(rad);
    return { x, y, label, color, anchor };
  });
  
  return (
    <div className="flex flex-col items-center">
      <h2 className="text-2xl font-bold mb-4 text-center text-ink">
        {title}
      </h2>
      
      <div className="relative" style={{ width: size, height: size / 2 + 100, overflow: 'visible' }}>
        {/* SVG gauge - Premium Fear & Greed style */}
        <svg
          viewBox="-40 0 350 200"
          className="w-full h-auto"
          style={{ overflow: 'visible' }}
        >
          <defs>
            {/* Smooth gradient: Blue → Teal → Amber → Red - UNIQUE ID per gauge */}
            <linearGradient id={gradientId} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#1e3a8a" />      {/* Ice Cold - Deep Blue */}
              <stop offset="10%" stopColor="#0891b2" />     {/* Cold - Cyan */}
              <stop offset="25%" stopColor="#06b6d4" />     {/* Cold-Neutral - Teal */}
              <stop offset="50%" stopColor="#64748b" />     {/* Neutral - Slate */}
              <stop offset="75%" stopColor="#f59e0b" />     {/* Warm - Amber */}
              <stop offset="90%" stopColor="#f97316" />     {/* Warm-Hot - Orange */}
              <stop offset="100%" stopColor="#dc2626" />    {/* Hot - Red */}
            </linearGradient>
            
            {/* Needle gradient for depth - UNIQUE ID */}
            <linearGradient id={needleGradientId} x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#f3f4f6" />
              <stop offset="100%" stopColor="#9ca3af" />
            </linearGradient>
            
            {/* Glow for active needle - UNIQUE ID */}
            <filter id={glowId}>
              <feGaussianBlur stdDeviation="2" result="coloredBlur"/>
              <feMerge>
                <feMergeNode in="coloredBlur"/>
                <feMergeNode in="SourceGraphic"/>
              </feMerge>
            </filter>
          </defs>
          
          {/* Background arc track (subtle) */}
          <path
            d="M 50 125 A 85 85 0 0 1 220 125"
            fill="none"
            stroke="#1f2937"
            strokeWidth="24"
            strokeLinecap="round"
            opacity="0.6"
          />
          
          {/* Main gradient arc - GREY ONLY when isInsufficientData is true */}
          <path
            d="M 50 125 A 85 85 0 0 1 220 125"
            fill="none"
            stroke={isInsufficientData ? '#4b5563' : `url(#${gradientId})`}
            strokeWidth="20"
            strokeLinecap="round"
            opacity={isInsufficientData ? 0.5 : 1}
          />
          
          {/* Tick marks at zone boundaries: 0, 20, 40, 60, 80, 100 */}
          {/* ONLY render ticks in the top semicircle (above the center line) */}
          {[0, 20, 40, 60, 80, 100].map((tickScore) => {
            const tickAngle = ((tickScore / 100) * 180) - 90;
            const tickRad = (tickAngle * Math.PI) / 180;
            const innerR = 70;
            const outerR = 85;
            const cx = 135; // Centered in viewBox 270
            const cy = 125; // Centered in viewBox 200
            const x1 = cx + innerR * Math.cos(tickRad);
            const y1 = cy + innerR * Math.sin(tickRad);
            const x2 = cx + outerR * Math.cos(tickRad);
            const y2 = cy + outerR * Math.sin(tickRad);
            
            // Skip ticks below the center line (y > cy means below in SVG coords)
            if (y2 > cy) {
              return null;
            }
            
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
          
          {/* Zone labels at angular midpoints - LEFT TO RIGHT around arc */}
          {zoneLabelPositions.map((pos, i) => (
            <text
              key={i}
              x={pos.x}
              y={pos.y}
              fill={pos.color}
              textAnchor={pos.anchor}
              fontWeight="600"
              style={{ fontSize: '11px' }}
            >
              {pos.label}
            </text>
          ))}
          
          {/* Premium needle with shadow - SHORTENED to end at arc (radius 85) */}
          {!isInsufficientData && (
            <g transform={`rotate(${needleAngle} 135 125)`} filter={`url(#${glowId})`}>
              {/* Needle shadow */}
              <path
                d="M 132 125 L 135 40 L 138 125 Z"
                fill="#000000"
                opacity="0.15"
                transform="translate(2, 2)"
              />
              {/* Needle body - tip at y=40 (85 pixels from center at y=125) */}
              <path
                d="M 132 125 L 135 40 L 138 125 Z"
                fill={`url(#${needleGradientId})`}
                stroke="#d1d5dc"
                strokeWidth="1"
              />
              {/* Needle hub (outer ring) */}
              <circle cx="135" cy="125" r="10" fill="#141a28" stroke="#374151" strokeWidth="2" />
              {/* Needle hub (inner circle) */}
              <circle cx="135" cy="125" r="6" fill={color} stroke="#f3f4f6" strokeWidth="1" />
            </g>
          )}
          
          {/* Insufficient data indicator */}
          {isInsufficientData && (
            <circle cx="135" cy="125" r="8" fill="#9ca3af" opacity="0.6" />
          )}
        </svg>
        
        {/* Big score number and zone label - CLEARLY BELOW the hub with no overlap */}
        <div className="absolute bottom-0 left-0 right-0 text-center pb-2">
          {isInsufficientData ? (
            <>
              <div className="text-4xl font-bold text-ink-muted">-</div>
              <div className="text-sm font-semibold mt-1 text-ink-muted uppercase tracking-wide">
                Insufficient Data
              </div>
            </>
          ) : (
            <>
              <div 
                className="text-5xl font-bold tabular-nums"
                style={{ color: textColor }}
              >
                {score.toFixed(1)}
              </div>
              <div 
                className="text-sm font-bold mt-1 uppercase tracking-wider"
                style={{ color: textColor }}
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
