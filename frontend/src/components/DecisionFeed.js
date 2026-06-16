import React from 'react';

const actionColors = {
  scale_up: { bg: '#1a2e1a', color: '#34a853', border: '#2d4a2d', icon: '↑' },
  scale_down: { bg: '#1a1a2e', color: '#8ab4f8', border: '#2d2d4a', icon: '↓' },
  hold: { bg: '#1c2128', color: '#9aa0a6', border: '#2d3748', icon: '—' },
};

const timeAgo = (ts) => {
  const diff = Date.now() / 1000 - ts;
  if (diff < 60) return `${Math.round(diff)}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  return `${Math.round(diff / 3600)}h ago`;
};

export default function DecisionFeed({ decisions, limit = 8 }) {
  const recent = decisions.slice(-limit).reverse();

  return (
    <div style={{ background: '#0d1117', borderRadius: '8px', padding: '16px 20px', border: '1px solid #1c2128' }}>
      <p style={{ margin: '0 0 14px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
        Decision Feed
      </p>
      {recent.length === 0 ? (
        <p style={{ color: '#5f6368', fontSize: '13px' }}>No decisions yet.</p>
      ) : recent.map(d => {
        const c = actionColors[d.action] || actionColors.hold;
        return (
          <div key={d.id} style={{ display: 'flex', alignItems: 'center', gap: '12px', padding: '8px 0', borderBottom: '1px solid #1c2128' }}>
            <div style={{ width: '28px', height: '28px', borderRadius: '6px', background: c.bg, border: `1px solid ${c.border}`, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: '14px', color: c.color, fontWeight: '700', flexShrink: 0 }}>
              {c.icon}
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '12px', fontWeight: '500', color: c.color, textTransform: 'uppercase' }}>
                  {d.action.replace('_', ' ')}
                </span>
                <span style={{ fontSize: '11px', color: '#5f6368' }}>{timeAgo(d.timestamp)}</span>
              </div>
              <p style={{ margin: '2px 0 0', fontSize: '11px', color: '#9aa0a6' }}>
                {d.service} · {d.current_replicas}→{d.target_replicas} replicas · {d.reason.replace(/_/g, ' ')}
              </p>
            </div>
            <div style={{ textAlign: 'right', flexShrink: 0 }}>
              <p style={{ margin: 0, fontSize: '11px', color: '#9aa0a6' }}>
                {Math.round(d.confidence * 100)}%
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}