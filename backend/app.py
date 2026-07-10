from fastapi import FastAPI, Response
from middleware.metrics import PrometheusMiddleware, metrics_endpoint
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
import logging

from database import engine, Base
from config import settings

from routes.auth import router as auth_router
from routes.projects import router as projects_router
from routes.datasets import router as datasets_router
from routes.training import router as training_router
from routes.models import router as models_router
from routes.experiments import router as experiments_router
from routes.deploy import router as deploy_router
from routes.monitoring import router as monitoring_router
from routes.rag import router as rag_router
from routes.team import router as team_router
from routes.reports import router as reports_router
from routes.cv import router as cv_router
from routes.notifications import router as notifications_router
from routes.api_keys import router as api_keys_router
from routes.ws import router as ws_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting NeuroStack AI...")
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables created.")
    yield
    logger.info("Shutting down NeuroStack AI...")


app = FastAPI(
    title="NeuroStack AI",
    description="Enterprise-grade AI Development Platform",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(projects_router, prefix="/api/projects", tags=["Projects"])
app.include_router(datasets_router, prefix="/api/datasets", tags=["Datasets"])
app.include_router(training_router, prefix="/api/training", tags=["Training"])
app.include_router(models_router, prefix="/api/models", tags=["Model Registry"])
app.include_router(experiments_router, prefix="/api/experiments", tags=["Experiments"])
app.include_router(deploy_router, prefix="/api/deploy", tags=["Deployment"])
app.include_router(monitoring_router, prefix="/api/monitoring", tags=["Monitoring"])
app.include_router(rag_router, prefix="/api/rag", tags=["RAG / Document Chat"])
app.include_router(team_router, prefix="/api/team", tags=["Team"])
app.include_router(reports_router, prefix="/api/reports", tags=["Reports"])
app.include_router(cv_router, prefix="/api/cv", tags=["Computer Vision"])
app.include_router(notifications_router, prefix="/api/notifications", tags=["Notifications"])
app.include_router(api_keys_router, prefix="/api/keys", tags=["API Keys"])
app.include_router(ws_router, prefix="/ws", tags=["WebSocket"])


@app.get("/")
def root():
    return {"message": "NeuroStack AI v1.0.0", "status": "operational"}


@app.get("/health")
def health():
    return {"status": "healthy", "service": "neurostack-ai"}

# ─── Additional routes (added in production pass) ─────────────────────────────
try:
    from routes.audit import router as audit_router
    app.include_router(audit_router, prefix="/api/audit", tags=["Audit Logs"])
except ImportError:
    pass

try:
    from routes.analytics import router as analytics_router
    app.include_router(analytics_router, prefix="/api/analytics", tags=["Analytics"])
except ImportError:
    pass

try:
    from routes.automl import router as automl_router
    app.include_router(automl_router, prefix="/api/automl", tags=["AutoML"])
except ImportError:
    pass

try:
    from routes.explainability import router as xai_router
    app.include_router(xai_router, prefix="/api/xai", tags=["Explainability"])
except ImportError:
    pass

try:
    from routes.billing import router as billing_router
    app.include_router(billing_router, prefix="/api/billing", tags=["Billing"])
except ImportError:
    pass

try:
    from routes.pipelines import router as pipelines_router
    app.include_router(pipelines_router, prefix="/api/pipelines", tags=["Pipelines"])
except ImportError:
    pass

try:
    from routes.forecasting import router as forecasting_router
    app.include_router(forecasting_router, prefix="/api/forecasting", tags=["Forecasting"])
except ImportError:
    pass
try:
    from routes.finetuning import router as finetuning_router
    app.include_router(finetuning_router, prefix="/api/finetuning", tags=["Fine-Tuning"])
except Exception as _e:
    import logging; logging.getLogger(__name__).warning(f"finetuning route failed: {_e}")
try:
    from middleware.security import SecurityMiddleware as _SM
    app.add_middleware(_SM)
except Exception as _e:
    pass
