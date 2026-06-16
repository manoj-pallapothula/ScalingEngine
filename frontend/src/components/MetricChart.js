import React from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine
} from 'recharts';

export default function MetricChart({ title, data, color = '#8ab4f8', unit = '', threshold = null }) {
  const latest = data?.[data.length - 1]?.value;
  const isAlert = threshold && latest > threshold;

  return (
    <div style={{ background: '#0d1117', borderRadius: '8px', padding: '16px 20px', border: `1px solid ${isAlert ? '#f28b82' : '#1c2128'}` }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '12px' }}>
        <div>
          <p style={{ margin: '0 0 2px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>{title}</p>
          <p style={{ margin: 0, fontSize: '24px', fontWeight: '400', color: isAlert ? '#f28b82' : '#e8eaed' }}>
            {latest !== undefined ? `${typeof latest === 'number' ? latest.toFixed(1) : latest}${unit}` : '—'}
          </p>
        </div>
        {isAlert && (
          <span style={{ fontSize: '11px', padding: '3px 10px', borderRadius: '4px', background: '#3c1f1e', color: '#f28b82', border: '1px solid #5c2b29', alignSelf: 'flex-start' }}>
            Above threshold
          </span>
        )}
      </div>
      <ResponsiveContainer width="100%" height={90}>
        <AreaChart data={data}>
          <defs>
            <linearGradient id={`g-${title}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={isAlert ? '#f28b82' : color} stopOpacity={0.15} />
              <stop offset="95%" stopColor={isAlert ? '#f28b82' : color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#1c2128" vertical={false} />
          <XAxis dataKey="time" stroke="#3c4043" tick={{ fontSize: 9, fill: '#5f6368' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
          <YAxis stroke="#3c4043" tick={{ fontSize: 9, fill: '#5f6368' }} axisLine={false} tickLine={false} width={28} />
          <Tooltip contentStyle={{ background: '#1c2128', border: '1px solid #3c4043', borderRadius: '4px', color: '#e8eaed', fontSize: '11px' }} cursor={{ stroke: '#3c4043' }} />
          {threshold && <ReferenceLine y={threshold} stroke="#f28b82" strokeDasharray="4 4" strokeWidth={1} />}
          <Area type="monotone" dataKey="value" stroke={isAlert ? '#f28b82' : color} strokeWidth={1.5} fill={`url(#g-${title})`} dot={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}