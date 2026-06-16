import React from 'react';

export default function ReplicaGauge({ service, current, min = 1, max = 10, action = 'hold' }) {
  const pct = ((current - min) / (max - min)) * 100;
  const actionColors = {
    scale_up: '#34a853',
    scale_down: '#8ab4f8',
    hold: '#9aa0a6',
  };
  const color = actionColors[action] || '#9aa0a6';

  return (
    <div style={{ background: '#0d1117', borderRadius: '8px', padding: '16px 20px', border: '1px solid #1c2128' }}>
      <p style={{ margin: '0 0 4px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
        {service} — Replicas
      </p>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: '12px', marginBottom: '12px' }}>
        <p style={{ margin: 0, fontSize: '36px', fontWeight: '300', color, letterSpacing: '-1px' }}>{current}</p>
        <p style={{ margin: '0 0 6px', fontSize: '13px', color: '#5f6368' }}>/ {max} max</p>
      </div>

      {/* Bar */}
      <div style={{ height: '6px', background: '#1c2128', borderRadius: '3px', overflow: 'hidden', marginBottom: '8px' }}>
        <div style={{ height: '100%', width: `${pct}%`, background: color, borderRadius: '3px', transition: 'width 0.5s ease' }} />
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between' }}>
        <span style={{ fontSize: '10px', color: '#5f6368' }}>min {min}</span>
        <span style={{ fontSize: '11px', color, fontWeight: '500', textTransform: 'uppercase' }}>
          {action.replace('_', ' ')}
        </span>
        <span style={{ fontSize: '10px', color: '#5f6368' }}>max {max}</span>
      </div>
    </div>
  );
}