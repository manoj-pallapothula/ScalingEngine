# ScalingEngine

Adaptive traffic-aware Kubernetes autoscaler. Reads RPS, error rate, p99 latency, and CPU simultaneously — scales up before users notice, scales down when load drops, never oscillates.


## The problem with existing autoscalers

Kubernetes HPA scales on CPU or memory. That's it. But CPU at 80% means nothing by itself — your service could have low CPU and still be returning 500s, or have high CPU and be handling traffic just fine with headroom to spare.

ScalingEngine reads four signals at once: request rate, error rate, p99 latency, and CPU. Each signal votes independently. Scale up votes take priority over scale down — availability over efficiency. The result is a scaling decision with a confidence score and a reason, not just a number.


## How it works

Traffic metrics arrive (RPS, error rate, p99, CPU)

↓

MultiSignalEvaluator — each signal votes independently

↓

CooldownManager — blocks if scaled in last 120s

Oscillation detector — blocks if up/down pattern detected

↓

ScalingDecision: SCALE_UP / SCALE_DOWN / HOLD + reason + confidence

↓

ScalingExecutor — patches Kubernetes Deployment replicas

↓

TimeSeriesForecaster — predicts load 5 minutes ahead

Next scale-up fires before traffic arrives


## What's inside

**Multi-signal evaluator**

Four signals, four independent votes. RPS per replica above 80% of target → scale up. Error rate above 5% → scale up. p99 latency above 300ms → scale up. CPU above 75% → scale up. Scale up votes always win over scale down. The winning vote becomes the decision with its confidence score.

**Cooldown and oscillation detection**

After every scale event, a 120-second cooldown blocks further decisions. If the engine has alternated between scale up and scale down three or more times in 10 minutes, oscillation is detected and scaling is suppressed until a human investigates.

**Predictive scaling**

Linear regression on recent RPS history forecasts load 5 minutes ahead. R² score becomes the confidence — if traffic is noisy and the model doesn't fit well, the forecast doesn't act. Only scales proactively when confidence is above 0.7. This is the same short-horizon approach Netflix uses internally.

**Simulation engine**

Four traffic patterns: gradual ramp, sudden spike, flash crowd, sine wave. The simulator feeds each pattern into the engine step by step and records every decision. Backtester replays historical metrics and evaluates what the engine would have done — useful for policy tuning before going live.

**Kubernetes integration**

Reads replica counts and patches Deployments via the Kubernetes API. MockKubernetesAPI runs locally so you don't need a real cluster. ScalingExecutor supports dry-run mode — logs decisions without executing for safe testing against real traffic.


## Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.13 |
| API | FastAPI + Uvicorn |
| Database | PostgreSQL + SQLAlchemy |
| Cache | Redis |
| ML | NumPy + scikit-learn (linear regression) |
| Kubernetes | Python requests + MockKubernetesAPI |
| Metrics | Prometheus + Grafana |
| Frontend | React + Recharts |
| Containers | Docker + Docker Compose |
| Tests | pytest — 123 tests, 90%+ coverage |


## Getting started

```bash
git clone https://github.com/manoj-pallapothula/ScalingEngine.git
cd ScalingEngine
python3.13 -m venv venv && source venv/bin/activate
pip install -r requirements.txt && pip install -e .
```

Start the stack:

```bash
docker compose -f docker/docker-compose.yml up -d
```

Start the frontend:

```bash
cd frontend && npm install && npm start
```

API at `http://localhost:8000/docs`
Dashboard at `http://localhost:3000`


## API

POST /api/v1/scaling/policy        register scaling policy

POST /api/v1/scaling/evaluate      evaluate metrics, get decision

GET  /api/v1/scaling/decisions     list recent decisions

GET  /api/v1/scaling/forecast/{s}  predicted traffic for next 5m

POST /api/v1/metrics/ingest        send traffic metrics

POST /api/v1/simulation/run        run traffic simulation

GET  /api/v1/kubernetes/replicas   current replica counts

---

## Tests

```bash
pytest
pytest --cov=scaling
```

123 tests across all five engines. Coverage above 90%.

---

## Layout

ScalingEngine/

├── scaling/

│   ├── engine/       multi-signal evaluator, cooldown, orchestrator

│   ├── metrics/      traffic collector, rolling windows, storage

│   ├── prediction/   linear regression forecaster, traffic patterns

│   ├── kubernetes/   client, mock API, executor

│   ├── simulation/   traffic simulator, backtester

│   ├── api/          FastAPI routes

│   └── utils/        config, logger

├── tests/            123 tests, 90%+ coverage

├── frontend/         React dashboard

└── docker/           docker-compose + Dockerfiles


**Manoj Kumar Pallapothula** — [LinkedIn](https://linkedin.com/in/manojkumarpallapothula) 