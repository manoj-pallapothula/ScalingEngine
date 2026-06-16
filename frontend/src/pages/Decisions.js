import React, { useState } from 'react';
import { useDecisions } from '../hooks/useScaling';

const actionColors = {
  scale_up: { color: '#34a853', bg: '#1a2e1a', border: '#2d4a2d' },
  scale_down: { color: '#8ab4f8', bg: '#1a1a2e', border: '#2d2d4a' },
  hold: { color: '#9aa0a6', bg: '#1c2128', border: '#2d3748' },
};

const timeAgo = (ts) => {
  const diff = Date.now() / 1000 - ts;
  if (diff < 60) return `${Math.round(diff)}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  return `${Math.round(diff / 3600)}h ago`;
};

const SERVICES = ['payment-service', 'auth-service', 'order-service'];

export default function Decisions() {
  const [service, setService] = useState('payment-service');
  const [filter, setFilter] = useState('all');
  const { decisions, loading } = useDecisions(service);

  const filtered = filter === 'all'
    ? decisions
    : decisions.filter(d => d.action === filter);

  const scaleUpCount = decisions.filter(d => d.action === 'scale_up').length;
  const scaleDownCount = decisions.filter(d => d.action === 'scale_down').length;
  const holdCount = decisions.filter(d => d.action === 'hold').length;

  return (
    <div style={{ padding: '24px 28px', maxWidth: '1280px', margin: '0 auto' }}>
      <div style={{ marginBottom: '20px', paddingBottom: '16px', borderBottom: '1px solid #1c2128', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
        <div>
          <h1 style={{ margin: '0 0 2px', fontSize: '20px', fontWeight: '400', color: '#e8eaed' }}>Scaling Decisions</h1>
          <p style={{ margin: 0, fontSize: '12px', color: '#9aa0a6' }}>Full history of engine decisions with reasons and confidence</p>
        </div>
        <select
          value={service}
          onChange={e => setService(e.target.value)}
          style={{ background: '#0d1117', border: '1px solid #1c2128', borderRadius: '6px', color: '#e8eaed', padding: '6px 12px', fontSize: '13px' }}
        >
          {SERVICES.map(s => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>

      {/* Summary */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '12px', marginBottom: '20px' }}>
        {[
          { label: 'Scale Ups', value: scaleUpCount, color: '#34a853' },
          { label: 'Scale Downs', value: scaleDownCount, color: '#8ab4f8' },
          { label: 'Hold', value: holdCount, color: '#9aa0a6' },
        ].map(item => (
          <div key={item.label} style={{ background: '#0d1117', borderRadius: '8px', padding: '16px 20px', border: '1px solid #1c2128' }}>
            <p style={{ margin: '0 0 4px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>{item.label}</p>
            <p style={{ margin: 0, fontSize: '28px', fontWeight: '400', color: item.color }}>{item.value}</p>
          </div>
        ))}
      </div>

      {/* Filter */}
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px' }}>
        {['all', 'scale_up', 'scale_down', 'hold'].map(f => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            style={{
              padding: '5px 14px', borderRadius: '20px', border: 'none',
              cursor: 'pointer', fontSize: '12px', fontWeight: '500',
              background: filter === f ? '#1a73e8' : '#0d1117',
              color: filter === f ? '#fff' : '#9aa0a6',
              textTransform: 'capitalize',
            }}
          >
            {f.replace('_', ' ')}
          </button>
        ))}
      </div>

      {/* Table */}
      <div style={{ background: '#0d1117', borderRadius: '8px', border: '1px solid #1c2128', overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ background: '#161b22' }}>
              {['Action', 'Service', 'Replicas', 'Reason', 'Confidence', 'When'].map(h => (
                <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.06em', fontWeight: '500', borderBottom: '1px solid #1c2128' }}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} style={{ padding: '40px', textAlign: 'center', color: '#5f6368' }}>Loading...</td></tr>
            ) : filtered.slice().reverse().map((d, i) => {
              const c = actionColors[d.action] || actionColors.hold;
              return (
                <tr key={d.id} style={{ background: i % 2 === 0 ? 'transparent' : '#0a0e16', borderBottom: '1px solid #1c2128' }}>
                  <td style={{ padding: '10px 16px' }}>
                    <span style={{ fontSize: '11px', fontWeight: '600', padding: '3px 10px', borderRadius: '4px', background: c.bg, color: c.color, border: `1px solid ${c.border}`, textTransform: 'uppercase' }}>
                      {d.action.replace('_', ' ')}
                    </span>
                  </td>
                  <td style={{ padding: '10px 16px', fontSize: '13px', color: '#e8eaed' }}>{d.service}</td>
                  <td style={{ padding: '10px 16px', fontSize: '13px', color: '#9aa0a6' }}>
                    {d.current_replicas} → <span style={{ color: c.color }}>{d.target_replicas}</span>
                  </td>
                  <td style={{ padding: '10px 16px', fontSize: '12px', color: '#9aa0a6' }}>
                    {d.reason.replace(/_/g, ' ')}
                  </td>
                  <td style={{ padding: '10px 16px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <div style={{ width: '40px', height: '4px', background: '#1c2128', borderRadius: '2px', overflow: 'hidden' }}>
                        <div style={{ width: `${d.confidence * 100}%`, height: '100%', background: c.color, borderRadius: '2px' }} />
                      </div>
                      <span style={{ fontSize: '11px', color: '#9aa0a6' }}>{Math.round(d.confidence * 100)}%</span>
                    </div>
                  </td>
                  <td style={{ padding: '10px 16px', fontSize: '12px', color: '#5f6368' }}>{timeAgo(d.timestamp)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}