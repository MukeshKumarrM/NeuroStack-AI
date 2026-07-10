# NeuroStack AI — Enterprise MLOps Platform

A production-ready enterprise AI and MLOps platform for the complete ML lifecycle: data → training → deployment → monitoring.

## Features

### Core Platform
- **Authentication** — JWT, refresh tokens, Google/GitHub OAuth, email verification, password reset
- **RBAC** — Admin/Editor/Viewer roles with project-level permissions
- **Team Management** — Invite members, manage roles, in-app + email notifications
- **API Keys** — Scoped keys with request counting
- **Audit Logs** — Full action trail for enterprise compliance
- **Billing** — Usage tracking with plan limits (Free/Pro/Enterprise)

### AI/ML Modules
- **Dataset Studio** — Upload CSV/Excel/JSON/Parquet/PDF/DOCX, real profiling, quality scoring, outlier detection
- **Training Studio** — Random Forest, XGBoost, LightGBM, CatBoost, Logistic Regression, SVM, MLP, Gradient Boosting
- **AutoML** — Optuna-powered hyperparameter search across multiple algorithms
- **Experiment Tracking** — Compare runs, metrics, charts, best model selection
- **Model Registry** — Versioning, champion models, downloads, model cards
- **Deployment Center** — REST API deployment, start/stop, live inference, health checks
- **Monitoring** — Real drift detection (data/accuracy/prediction), alerts, time-series charts
- **RAG Platform** — PDF/DOCX/TXT ingestion, Qdrant vector search, LLM answers (OpenAI/Anthropic)
- **Computer Vision Lab** — YOLO object detection, ResNet classification, Tesseract OCR, segmentation
- **Pipeline Builder** — Multi-stage ML workflow DAGs with real execution
- **Explainable AI** — SHAP values, LIME explanations, feature importance
- **Forecasting** — Prophet time-series forecasting with anomaly detection
- **Analytics** — Usage, model performance, deployment stats, algorithm popularity

### DevOps
- **Docker** + **Docker Compose** — All services containerized
- **Kubernetes** — Production manifests, HPA, PVC, Ingress
- **Helm Chart** — Parametric K8s deployment
- **Terraform** — AWS/EKS infrastructure as code
- **GitHub Actions** — Full CI/CD with tests, security scan, multi-env deploy
- **Prometheus** + **Grafana** — Metrics and dashboards

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Node.js 20+ (frontend dev)
- Python 3.11+ (backend dev)

### 1. Environment Setup
```bash
cp backend/.env.example backend/.env
# Edit backend/.env with your API keys
```

### 2. Start All Services
```bash
docker-compose up -d
```

This starts: PostgreSQL, Redis, MinIO, Qdrant, Backend API, Frontend, Prometheus, Grafana.

### 3. Access the Platform
| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/api/docs |
| MinIO Console | http://localhost:9001 |
| Grafana | http://localhost:3001 |
| Qdrant | http://localhost:6333/dashboard |

### 4. Development Mode
```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn app:app --reload

# Frontend
cd frontend && npm install && npm run dev
```

## Architecture

```
frontend/          Next.js 14 (App Router, TypeScript, Tailwind)
backend/           FastAPI (Python 3.11)
  ├── routes/      REST API endpoints
  ├── ml/          ML training engine
  ├── rag/         RAG service (Qdrant + LLM)
  ├── middleware/  Prometheus metrics
  ├── models/      SQLAlchemy ORM
  ├── services/    Auth, Email
  └── tests/       Pytest test suite
infra/
  ├── k8s/         Kubernetes manifests
  ├── helm/        Helm chart
  ├── terraform/   AWS IaC
  ├── prometheus/  Metrics config
  └── grafana/     Dashboard config
```

## API Documentation

Swagger UI: `http://localhost:8000/api/docs`
ReDoc: `http://localhost:8000/api/redoc`

### Key Endpoints
```
POST /api/auth/register        Register
POST /api/auth/login           Login → JWT
GET  /api/auth/me              Current user
POST /api/training/start       Start ML training
GET  /api/training/{id}/status Training status (also WS: /ws/training/{id})
POST /api/deploy/{id}/predict  Run inference
POST /api/rag/documents/upload Upload document
POST /api/rag/chat             Chat with document
POST /api/cv/analyze           Computer vision inference
POST /api/automl/run           AutoML search
POST /api/forecasting/forecast Time-series forecast
GET  /api/analytics/overview   Platform analytics
GET  /metrics                  Prometheus metrics
```

## Running Tests
```bash
cd backend
pip install pytest httpx pytest-asyncio
python -m pytest tests/ -v
```

## Deployment

### Kubernetes
```bash
kubectl apply -f infra/k8s/
```

### Helm
```bash
helm install neurostack infra/helm/neurostack/ \
  --set env.SECRET_KEY=your-secret \
  --set env.ANTHROPIC_API_KEY=your-key
```

### Terraform (AWS)
```bash
cd infra/terraform
terraform init && terraform plan && terraform apply
```

## Environment Variables

See `backend/.env.example` for full configuration reference.

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, TypeScript, Tailwind CSS, Framer Motion, Chart.js |
| Backend | FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL 16 |
| Cache | Redis 7 |
| Object Storage | MinIO (S3-compatible) |
| Vector DB | Qdrant |
| ML | scikit-learn, XGBoost, LightGBM, PyTorch |
| AI | OpenAI GPT-4o-mini / Anthropic Claude |
| CV | Ultralytics YOLO, torchvision ResNet, Tesseract |
| DevOps | Docker, Kubernetes, Helm, Terraform, GitHub Actions |
| Monitoring | Prometheus, Grafana |

---

## Changelog

### v1.0.1 — Dependency Audit & Fix (2026-06-27)

**Backend `requirements.txt`**

| # | Issue | Fix |
|---|-------|-----|
| 1 | `seaborn==1.0.0` — non-existent version caused `pip install` to fail | Changed to `seaborn==0.13.2` |
| 2 | `langchain==0.3.4` + `langchain-community==0.3.4` — conflicting transitive `langchain-core` pins caused resolver error | Bumped to `langchain==0.3.7`, `langchain-community==0.3.7`, `langchain-openai==0.2.7`; added explicit `langchain-core==0.3.21` pin |
| 2b | `openai==1.52.0` — `langchain-openai==0.2.7` requires `openai>=1.54.0,<2.0.0`; 1.52.0 falls below the minimum | Bumped to `openai==1.57.0` (stable 1.x, satisfies constraint) |
| 3 | `email-validator` missing — `pydantic.EmailStr` (used in `routes/auth.py`, `routes/team.py`) raises `ImportError` at startup without it | Added `email-validator==2.2.0`; also declared `pydantic[email]==2.9.2` |
| 4 | `prometheus-client` missing — `middleware/metrics.py` imports it (falls back gracefully but package must be declared) | Added `prometheus-client==0.21.0` |

**Frontend `package.json`**

| # | Issue | Fix |
|---|-------|-----|
| 5 | `@radix-ui/react-badge: "1.0.0"` — this package does not exist on npm; Radix UI has no Badge primitive, causing `npm install` to fail | Removed entirely (the `QualityBadge` component in `datasets/page.tsx` is a plain inline component and does not import it) |
| 6 | `react-markdown` missing — `src/app/rag-chat/page.tsx` imports `ReactMarkdown` from `"react-markdown"` but the package was absent from `package.json` | Added `"react-markdown": "^9.0.1"` |
