import React, { useState } from 'react';
import MetricChart from '../components/MetricChart';
import DecisionFeed from '../components/DecisionFeed';
import ReplicaGauge from '../components/ReplicaGauge';
import { useMetrics, useDecisions } from '../hooks/useScaling';

const SERVICES = ['payment-service', 'auth-service', 'order-service'];

function buildChartData(value, points = 20) {
  const now = Date.now();
  return Array.from({ length: points }, (_, i) => ({
    time: new Date(now - (points - i) * 15000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    value: Math.max(0, value + (Math.random() - 0.5) * value * 0.1),
  }));
}

function MetricTile({ label, value, color, sub, alert }) {
  return (
    <div style={{ background: '#292a2d', borderRadius: '4px', padding: '14px 16px', border: `1px solid ${alert ? '#f28b82' : '#3c4043'}` }}>
      <p style={{ margin: '0 0 6px', fontSize: '11px', color: '#9aa0a6', letterSpacing: '0.03em' }}>{label}</p>
      <p style={{ margin: '0 0 2px', fontSize: '22px', fontWeight: '400', color: alert ? '#f28b82' : color, letterSpacing: '-0.5px' }}>{value}</p>
      {sub && <p style={{ margin: 0, fontSize: '11px', color: '#5f6368' }}>{sub}</p>}
      {alert && <p style={{ margin: '4px 0 0', fontSize: '10px', color: '#f28b82' }}>⚠ Above threshold</p>}
    </div>
  );
}

export default function Dashboard() {
  const [service, setService] = useState('payment-service');
  const { metrics } = useMetrics(service);
  const { decisions } = useDecisions(service);

  const latestDecision = decisions[decisions.length - 1];
  const scaleUps = decisions.filter(d => d.action === 'scale_up').length;
  const scaleDowns = decisions.filter(d => d.action === 'scale_down').length;

  const rpsData = metrics ? buildChartData(metrics.rps) : [];
  const latencyData = metrics ? buildChartData(metrics.latency_p99) : [];
  const cpuData = metrics ? buildChartData(metrics.cpu_usage) : [];
  const errorData = metrics ? buildChartData(metrics.error_rate * 100) : [];

  return (
    <div style={{ padding: '20px 24px' }}>
      {/* Breadcrumb */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '16px' }}>
        <span style={{ fontSize: '12px', color: '#9aa0a6' }}>ScalingEngine</span>
        <span style={{ color: '#5f6368' }}>/</span>
        <span style={{ fontSize: '12px', color: '#e8eaed' }}>Overview</span>
        <div style={{ marginLeft: 'auto', display: 'flex', gap: '8px' }}>
          {SERVICES.map(s => (
            <button key={s} onClick={() => setService(s)} style={{
              padding: '4px 12px', borderRadius: '4px', border: '1px solid #3c4043',
              background: service === s ? '#1a3a5c' : 'transparent',
              color: service === s ? '#8ab4f8' : '#9aa0a6',
              fontSize: '12px', cursor: 'pointer',
            }}>{s.replace('-service', '')}</button>
          ))}
        </div>
      </div>

      {/* Status bar */}
      <div style={{ background: '#1a2e1a', border: '1px solid #2d4a2d', borderRadius: '4px', padding: '8px 16px', marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '12px' }}>
        <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#34a853' }} />
        <span style={{ fontSize: '12px', color: '#34a853', fontWeight: '500' }}>No incidents · {service}</span>
        <span style={{ fontSize: '12px', color: '#5f6368', marginLeft: 'auto' }}>
          {scaleUps} scale-ups · {scaleDowns} scale-downs · Last evaluated just now
        </span>
      </div>

      {/* KPI row */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: '8px', marginBottom: '16px' }}>
        <MetricTile label="Replicas" value={metrics?.current_replicas || 1} color="#8ab4f8" sub={`RPS/replica: ${metrics?.rps_per_replica?.toFixed(0) || 0}`} />
        <MetricTile label="Request Rate" value={`${metrics?.rps?.toFixed(0) || 0} /s`} color="#e8eaed" sub="1m average" />
        <MetricTile label="p99 Latency" value={`${metrics?.latency_p99?.toFixed(0) || 0}ms`} color={metrics?.latency_p99 > 300 ? '#f28b82' : '#81c995'} sub="99th percentile" alert={metrics?.latency_p99 > 300} />
        <MetricTile label="Error Rate" value={`${metrics ? (metrics.error_rate * 100).toFixed(2) : 0}%`} color={metrics?.error_rate > 0.05 ? '#f28b82' : '#81c995'} sub="5xx responses" alert={metrics?.error_rate > 0.05} />
        <MetricTile label="CPU" value={`${metrics?.cpu_usage?.toFixed(0) || 0}%`} color={metrics?.cpu_usage > 75 ? '#f28b82' : '#fbbc04'} sub="across pods" alert={metrics?.cpu_usage > 75} />
      </div>

      {/* Charts grid */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: '8px', marginBottom: '16px' }}>
        <MetricChart title="Request Rate (RPS)" data={rpsData} color="#8ab4f8" />
        <MetricChart title="p99 Latency (ms)" data={latencyData} color="#81c995" threshold={300} />
        <MetricChart title="CPU Usage (%)" data={cpuData} color="#fbbc04" threshold={75} />
      </div>

      {/* Bottom row */}
      <div style={{ display: 'grid', gridTemplateColumns: '180px 1fr', gap: '8px' }}>
        <ReplicaGauge
          service={service}
          current={metrics?.current_replicas || 1}
          min={1} max={10}
          action={latestDecision?.action || 'hold'}
        />
        <DecisionFeed decisions={decisions} limit={6} />
      </div>
    </div>
  );
}