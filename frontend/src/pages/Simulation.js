import React, { useState } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { useSimulation } from '../hooks/useScaling';

const PATTERNS = ['gradual_ramp', 'sudden_spike', 'flash_crowd', 'sine_wave'];
const SERVICES = ['payment-service', 'auth-service', 'order-service'];

export default function Simulation() {
  const { result, loading, runSimulation } = useSimulation();
  const [config, setConfig] = useState({
    service: 'payment-service',
    pattern: 'gradual_ramp',
    base_rps: 50,
    peak_rps: 300,
    duration_seconds: 1800,
    step_seconds: 60,
    min_replicas: 1,
    max_replicas: 8,
    target_rps_per_replica: 100,
    cooldown_seconds: 30,
  });

  const chartData = result?.steps?.map(s => ({
    time: new Date(s.timestamp * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    rps: Math.round(s.rps),
    replicas: s.replicas,
  })) || [];

  return (
    <div style={{ padding: '24px 28px', maxWidth: '1280px', margin: '0 auto' }}>
      <div style={{ marginBottom: '20px', paddingBottom: '16px', borderBottom: '1px solid #1c2128' }}>
        <h1 style={{ margin: '0 0 2px', fontSize: '20px', fontWeight: '400', color: '#e8eaed' }}>Traffic Simulation</h1>
        <p style={{ margin: 0, fontSize: '12px', color: '#9aa0a6' }}>Run a traffic pattern and watch the engine respond</p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '300px 1fr', gap: '20px' }}>
        {/* Config panel */}
        <div style={{ background: '#0d1117', borderRadius: '8px', padding: '20px', border: '1px solid #1c2128' }}>
          <p style={{ margin: '0 0 16px', fontSize: '12px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>Configuration</p>

          {[
            { label: 'Service', key: 'service', type: 'select', options: SERVICES },
            { label: 'Pattern', key: 'pattern', type: 'select', options: PATTERNS },
            { label: 'Base RPS', key: 'base_rps', type: 'number' },
            { label: 'Peak RPS', key: 'peak_rps', type: 'number' },
            { label: 'Duration (s)', key: 'duration_seconds', type: 'number' },
            { label: 'Step (s)', key: 'step_seconds', type: 'number' },
            { label: 'Min Replicas', key: 'min_replicas', type: 'number' },
            { label: 'Max Replicas', key: 'max_replicas', type: 'number' },
            { label: 'Target RPS/Replica', key: 'target_rps_per_replica', type: 'number' },
            { label: 'Cooldown (s)', key: 'cooldown_seconds', type: 'number' },
          ].map(field => (
            <div key={field.key} style={{ marginBottom: '12px' }}>
              <label style={{ display: 'block', fontSize: '11px', color: '#9aa0a6', marginBottom: '4px' }}>{field.label}</label>
              {field.type === 'select' ? (
                <select
                  value={config[field.key]}
                  onChange={e => setConfig(c => ({ ...c, [field.key]: e.target.value }))}
                  style={{ width: '100%', background: '#161b22', border: '1px solid #1c2128', borderRadius: '4px', color: '#e8eaed', padding: '6px 8px', fontSize: '12px' }}
                >
                  {field.options.map(o => <option key={o} value={o}>{o}</option>)}
                </select>
              ) : (
                <input
                  type="number"
                  value={config[field.key]}
                  onChange={e => setConfig(c => ({ ...c, [field.key]: Number(e.target.value) }))}
                  style={{ width: '100%', background: '#161b22', border: '1px solid #1c2128', borderRadius: '4px', color: '#e8eaed', padding: '6px 8px', fontSize: '12px' }}
                />
              )}
            </div>
          ))}

          <button
            onClick={() => runSimulation(config)}
            disabled={loading}
            style={{
              width: '100%', padding: '10px', borderRadius: '6px', border: 'none',
              background: loading ? '#1c2128' : '#1a73e8', color: loading ? '#5f6368' : '#fff',
              fontSize: '13px', fontWeight: '500', cursor: loading ? 'not-allowed' : 'pointer',
              marginTop: '4px',
            }}
          >
            {loading ? 'Running...' : 'Run Simulation'}
          </button>
        </div>

        {/* Results */}
        <div>
          {result && (
            <>
              {/* Summary */}
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '12px', marginBottom: '16px' }}>
                {[
                  { label: 'Scale Ups', value: result.total_scale_ups, color: '#34a853' },
                  { label: 'Scale Downs', value: result.total_scale_downs, color: '#8ab4f8' },
                  { label: 'Max Replicas', value: result.max_replicas_reached, color: '#fbbc04' },
                  { label: 'Steps', value: result.steps?.length, color: '#9aa0a6' },
                ].map(item => (
                  <div key={item.label} style={{ background: '#0d1117', borderRadius: '8px', padding: '14px 16px', border: '1px solid #1c2128' }}>
                    <p style={{ margin: '0 0 4px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{item.label}</p>
                    <p style={{ margin: 0, fontSize: '24px', fontWeight: '400', color: item.color }}>{item.value}</p>
                  </div>
                ))}
              </div>

              {/* Chart */}
              <div style={{ background: '#0d1117', borderRadius: '8px', padding: '20px', border: '1px solid #1c2128' }}>
                <p style={{ margin: '0 0 16px', fontSize: '11px', color: '#9aa0a6', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                  RPS vs Replicas Over Time
                </p>
                <ResponsiveContainer width="100%" height={280}>
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1c2128" vertical={false} />
                    <XAxis dataKey="time" stroke="#3c4043" tick={{ fontSize: 10, fill: '#5f6368' }} axisLine={false} tickLine={false} interval="preserveStartEnd" />
                    <YAxis yAxisId="rps" stroke="#3c4043" tick={{ fontSize: 10, fill: '#5f6368' }} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="replicas" orientation="right" stroke="#3c4043" tick={{ fontSize: 10, fill: '#5f6368' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ background: '#1c2128', border: '1px solid #3c4043', borderRadius: '4px', color: '#e8eaed', fontSize: '11px' }} />
                    <Legend wrapperStyle={{ fontSize: '11px', color: '#9aa0a6' }} />
                    <Line yAxisId="rps" type="monotone" dataKey="rps" stroke="#8ab4f8" strokeWidth={2} dot={false} name="RPS" />
                    <Line yAxisId="replicas" type="stepAfter" dataKey="replicas" stroke="#34a853" strokeWidth={2} dot={false} name="Replicas" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </>
          )}

          {!result && !loading && (
            <div style={{ background: '#0d1117', borderRadius: '8px', padding: '60px', border: '1px solid #1c2128', textAlign: 'center', color: '#5f6368' }}>
              Configure a traffic pattern and click Run Simulation
            </div>
          )}

          {loading && (
            <div style={{ background: '#0d1117', borderRadius: '8px', padding: '60px', border: '1px solid #1c2128', textAlign: 'center', color: '#9aa0a6' }}>
              Running simulation...
            </div>
          )}
        </div>
      </div>
    </div>
  );
}