import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API = process.env.REACT_APP_API_URL || 'http://localhost:8000';

export function useMetrics(service) {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetch = () => {
      axios.get(`${API}/api/v1/metrics/${service}`)
        .then(res => setMetrics(res.data))
        .catch(() => setMetrics(generateMockMetrics(service)));
    };
    fetch();
    const interval = setInterval(fetch, 15000);
    return () => clearInterval(interval);
  }, [service]);

  return { metrics, loading: loading && !metrics };
}

export function useDecisions(service) {
  const [decisions, setDecisions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/api/v1/scaling/decisions${service ? `?service=${service}` : ''}`)
      .then(res => setDecisions(res.data.decisions || []))
      .catch(() => setDecisions(generateMockDecisions()))
      .finally(() => setLoading(false));
  }, [service]);

  return { decisions, loading };
}

export function useSimulation() {
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const runSimulation = useCallback(async (params) => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.post(`${API}/api/v1/simulation/run`, params);
      setResult(res.data);
    } catch (err) {
      setResult(generateMockSimulation(params));
    } finally {
      setLoading(false);
    }
  }, []);

  return { result, loading, error, runSimulation };
}

export function useForecast(service, currentReplicas = 1) {
  const [forecast, setForecast] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    axios.get(`${API}/api/v1/scaling/forecast/${service}?current_replicas=${currentReplicas}`)
      .then(res => setForecast(res.data))
      .catch(() => setForecast(generateMockForecast(service)))
      .finally(() => setLoading(false));
  }, [service, currentReplicas]);

  return { forecast, loading };
}

// ── Mock data ─────────────────────────────────────────────────────────────────
function generateMockMetrics(service) {
  const hour = new Date().getHours();
  const timeMultiplier = hour >= 9 && hour <= 18 ? 1.0 : 0.4;
  const rps = 100 * timeMultiplier + (Math.random() - 0.5) * 20;
  return {
    service,
    rps: Math.round(rps),
    error_rate: 0.01 + Math.random() * 0.02,
    latency_p99: 120 + Math.random() * 80,
    latency_p95: 80 + Math.random() * 50,
    latency_p50: 40 + Math.random() * 20,
    cpu_usage: 35 + Math.random() * 25,
    memory_usage: 50 + Math.random() * 15,
    current_replicas: 2,
    rps_per_replica: Math.round(rps / 2),
    is_healthy: true,
  };
}

function generateMockDecisions() {
  const actions = ['scale_up', 'hold', 'hold', 'scale_down', 'hold'];
  const reasons = ['high_rps', 'stable', 'stable', 'low_rps', 'stable'];
  return Array.from({ length: 10 }, (_, i) => ({
    id: `dec-${i}`,
    service: 'payment-service',
    action: actions[i % actions.length],
    current_replicas: 2 + (i % 3),
    target_replicas: 2 + (i % 3) + (actions[i % actions.length] === 'scale_up' ? 1 : 0),
    replica_delta: actions[i % actions.length] === 'scale_up' ? 1 : actions[i % actions.length] === 'scale_down' ? -1 : 0,
    reason: reasons[i % reasons.length],
    confidence: 0.7 + Math.random() * 0.3,
    timestamp: Date.now() / 1000 - i * 120,
    message: reasons[i % reasons.length] === 'stable' ? 'All signals within normal range' : 'RPS per replica exceeded threshold',
  }));
}

function generateMockSimulation(params) {
  const steps = [];
  let replicas = params.min_replicas || 1;
  const stepCount = (params.duration_seconds || 1800) / (params.step_seconds || 60);

  for (let i = 0; i < stepCount; i++) {
    const progress = i / stepCount;
    const rps = (params.base_rps || 50) + ((params.peak_rps || 300) - (params.base_rps || 50)) * progress;
    const needed = Math.ceil(rps / (params.target_rps_per_replica || 100));
    if (needed > replicas && replicas < (params.max_replicas || 10)) replicas++;
    else if (needed < replicas * 0.4 && replicas > (params.min_replicas || 1)) replicas--;

    steps.push({
      step: i,
      timestamp: Date.now() / 1000 + i * (params.step_seconds || 60),
      rps: Math.round(rps),
      replicas,
      decision: { action: needed > replicas ? 'scale_up' : 'hold', reason: 'high_rps' },
    });
  }

  return {
    service: params.service,
    pattern_name: params.pattern,
    steps,
    total_scale_ups: steps.filter(s => s.decision.action === 'scale_up').length,
    total_scale_downs: 0,
    max_replicas_reached: Math.max(...steps.map(s => s.replicas)),
    min_replicas: Math.min(...steps.map(s => s.replicas)),
  };
}

function generateMockForecast(service) {
  const now = Date.now() / 1000;
  const points = Array.from({ length: 6 }, (_, i) => ({
    timestamp: now + i * 60,
    predicted_rps: 100 + i * 15 + (Math.random() - 0.5) * 10,
    lower_bound: 80 + i * 15,
    upper_bound: 120 + i * 15,
    confidence: 0.85,
  }));
  return {
    service,
    overall_confidence: 0.85,
    peak_predicted_rps: Math.max(...points.map(p => p.predicted_rps)),
    recommendation: 'scale_up',
    recommended_replicas: 3,
    horizon_minutes: 5,
    points,
  };
}