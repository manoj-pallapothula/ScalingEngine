import React, { useState } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine, Legend
} from 'recharts';
import { useForecast } from '../hooks/useScaling';

const SERVICES = ['payment-service', 'auth-service', 'order-service'];

export default function Forecast() {
  const [service, setService] = useState('payment-service');
  const [replicas, setReplicas] = useState(2);
  const { forecast, loading } = useForecast(service, replicas);

  const chartData = forecast?.points?.map(p => ({
    time: new Date(p.timestamp * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    predicted: Math.round(p.predicted_rps),
    lower: Math.round(p.lower_bound),
    upper: Math.round(p.upper_bound),
  })) || [];

  const recColors = {
    scale_up: '#34a853',
    scale_down: '#8ab4f8',
    hold: '#9aa0a6',
  };
  const recColor = recColors[forecast?.recommendation] || '#9aa0a6';
  const capacity = replicas * 100;

  return (
    <div style={{ padding: '24px 28px', maxWidth: '1280px', margin: '0 auto' }}>
      <div style={{ marginBottom: '20px', paddingBottom: '16px', borderBottom: '1px solid #1c2128', display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end' }}>
        <div>
          <h1 style={{ margin: '0 0 2px', fontSize: '20px', fontWeight: '400', color: '#e8eaed' }}>Traffic Forecast</h1>
          <p style={{ margin: 0, fontSize: '12px', color: '#9aa0a6' }}>
            Predicted RPS for next {forecast?.horizon_minutes || 5} minutes — linear regression on recent history
          </p>
        </div>
        <div style={{ display: 'flex', gap: '10px' }}>
          <select
            value={service}
            onChange={e => setService(e.target.value)}
            style={{ background: '#0d1117', border: '1px solid #1c2128', borderRadius: '6px', color: '#e8eaed', padding: '6px 12px', fontSize: '13px' }}
          >
            {SERVICES.map(s => <option key={s} value={s}>{s}</option>)}
          </select>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', background: '#0d1117', border: '1px solid #1c2128', borderRadius: '6px', padding: '0 12px' }}>
            <span style={{ fontSize: '12px', color: '#9aa0a6' }}>Replicas:</span>
            <input
              type="number"
              value={replicas}
              min={1} max={20}
              onChange={e => setReplicas(Number(e.target.value))}
              style={{ width: '40px', background: 'transparent', border: 'none', color: '#e8eaed', fontSize: '13px', textAlign: 'center' }}
            />
          </div>
        </div>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '60px', color: '#5f6368' }}>Loading forecast...</div>
      ) : forecast ? (
        <>
          {/* Recommendation banner */}
          <div style={{
            background: recColor + '15',
            border: `1px solid ${recColor}44`,
            borderRadius: '8px', padding: '16px 20px',
            marginBottom: '20px', display: 'flex',
            justifyContent: 'space-between', alignItems: 'center',
          }}>
            <div>
              <p style={{ margin: '0 0 2px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                Recommendation
              </p>
              <p style={{ margin: 0, fontSize: '20px', fontWeight: '500', color: recColor, textTransform: 'capitalize' }}>
                {forecast.recommendation.replace('_', ' ')}
                {forecast.recommended_replicas && ` → ${forecast.recommended_replicas} replicas`}
              </p>
            </div>
            <div style={{ display: 'flex', gap: '24px' }}>
              {[
                { label: 'Peak Predicted', value: `${forecast.peak_predicted_rps?.toFixed(0)} RPS`, color: '#e8eaed' },
                { label: 'Current Capacity', value: `${capacity} RPS`, color: '#9aa0a6' },
                { label: 'Confidence', value: `${(forecast.overall_confidence * 100).toFixed(0)}%`, color: recColor },
              ].map(item => (
                <div key={item.label} style={{ textAlign: 'right' }}>
                  <p style={{ margin: '0 0 2px', fontSize: '11px', color: '#9aa0a6' }}>{item.label}</p>
                  <p style={{ margin: 0, fontSize: '16px', fontWeight: '500', color: item.color }}>{item.value}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Forecast chart */}
          <div style={{ background: '#0d1117', borderRadius: '8px', padding: '20px', border: '1px solid #1c2128' }}>
            <p style={{ margin: '0 0 16px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
              Predicted RPS — Next {forecast.horizon_minutes} Minutes
            </p>
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="pred-grad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8ab4f8" stopOpacity={0.2} />
                    <stop offset="95%" stopColor="#8ab4f8" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="bound-grad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#fbbc04" stopOpacity={0.1} />
                    <stop offset="95%" stopColor="#fbbc04" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1c2128" vertical={false} />
                <XAxis dataKey="time" stroke="#3c4043" tick={{ fontSize: 10, fill: '#5f6368' }} axisLine={false} tickLine={false} />
                <YAxis stroke="#3c4043" tick={{ fontSize: 10, fill: '#5f6368' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: '#1c2128', border: '1px solid #3c4043', borderRadius: '4px', color: '#e8eaed', fontSize: '11px' }} />
                <Legend wrapperStyle={{ fontSize: '11px', color: '#9aa0a6' }} />
                <ReferenceLine y={capacity} stroke="#34a853" strokeDasharray="4 4" label={{ value: 'Current capacity', fill: '#34a853', fontSize: 10 }} />
                <Area type="monotone" dataKey="upper" stroke="none" fill="url(#bound-grad)" name="Upper bound" />
                <Area type="monotone" dataKey="predicted" stroke="#8ab4f8" strokeWidth={2} fill="url(#pred-grad)" name="Predicted RPS" />
                <Area type="monotone" dataKey="lower" stroke="none" fill="transparent" name="Lower bound" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </>
      ) : (
        <div style={{ textAlign: 'center', padding: '60px', color: '#5f6368' }}>
          No forecast available — not enough history yet
        </div>
      )}
    </div>
  );
}