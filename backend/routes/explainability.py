"""
Explainable AI (XAI) — SHAP values, feature importance, LIME explanations.
Works with any trained sklearn-compatible model stored in the model registry.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from database import get_db
from models.models import ModelVersion, Dataset, User
from services.auth import get_current_user
import logging, os, io

router = APIRouter()
logger = logging.getLogger(__name__)


class ExplainRequest(BaseModel):
    model_id: str
    dataset_id: Optional[str] = None
    sample_indices: Optional[List[int]] = None   # rows to explain; None = use test split
    method: str = "shap"                          # shap | lime | feature_importance
    max_samples: int = 100


def _load_artifact(model_version: ModelVersion):
    """Load model artifact from local disk or MinIO."""
    from ml.trainer import load_model
    path = model_version.file_path
    if path and os.path.exists(path):
        return load_model(path)
    if path:
        try:
            from storage.minio_client import get_minio_client
            from config import settings
            import tempfile
            mc = get_minio_client()
            with tempfile.NamedTemporaryFile(suffix=".joblib", delete=False) as f:
                mc.fget_object(settings.MINIO_BUCKET, path, f.name)
                return load_model(f.name)
        except Exception as e:
            logger.warning(f"MinIO load failed: {e}")
    raise FileNotFoundError(f"Model file not found: {path}")


def _load_data(dataset: Dataset, target_col: str, max_samples: int):
    """Load and preprocess dataset, return X, y, feature_names."""
    from ml.trainer import load_csv, preprocess
    if os.path.exists(dataset.file_path):
        df = load_csv(dataset.file_path)
    else:
        from storage.minio_client import get_minio_client
        from config import settings
        mc = get_minio_client()
        resp = mc.get_object(settings.MINIO_BUCKET, dataset.file_path)
        df = load_csv(resp.read())

    X, y, feature_names = preprocess(df, target_col)
    if len(X) > max_samples:
        import numpy as np
        idx = np.random.choice(len(X), max_samples, replace=False)
        X, y = X[idx], y[idx]
    return X, y, feature_names


@router.post("/explain")
def explain_model(
    req: ExplainRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    model_version = db.query(ModelVersion).filter(ModelVersion.id == req.model_id).first()
    if not model_version:
        raise HTTPException(status_code=404, detail="Model not found")

    try:
        artifact = _load_artifact(model_version)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))

    model = artifact.get("model") if isinstance(artifact, dict) else artifact
    scaler = artifact.get("scaler") if isinstance(artifact, dict) else None
    feature_names = artifact.get("feature_names") if isinstance(artifact, dict) else None
    task_type = (artifact.get("task_type") if isinstance(artifact, dict) else None) or "classification"

    # --- Feature Importance (always available for tree models) ---
    if req.method == "feature_importance" or not req.dataset_id:
        importance = []
        if hasattr(model, "feature_importances_"):
            vals = model.feature_importances_.tolist()
            names = feature_names or [f"feature_{i}" for i in range(len(vals))]
            importance = sorted(
                [{"feature": n, "importance": round(v, 6)} for n, v in zip(names, vals)],
                key=lambda x: x["importance"], reverse=True
            )
        elif hasattr(model, "coef_"):
            import numpy as np
            coef = model.coef_
            if coef.ndim > 1:
                coef = np.abs(coef).mean(axis=0)
            vals = coef.tolist()
            names = feature_names or [f"feature_{i}" for i in range(len(vals))]
            importance = sorted(
                [{"feature": n, "importance": round(abs(v), 6)} for n, v in zip(names, vals)],
                key=lambda x: x["importance"], reverse=True
            )

        return {
            "method": "feature_importance",
            "model_id": req.model_id,
            "model_name": model_version.name,
            "feature_importance": importance[:30],
        }

    # Load dataset for SHAP / LIME
    dataset = db.query(Dataset).filter(Dataset.id == req.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    metrics = model_version.metrics or {}
    target_col = metrics.get("target") or (
        artifact.get("target") if isinstance(artifact, dict) else None
    )
    if not target_col:
        # guess: last column
        from ml.trainer import load_csv
        if os.path.exists(dataset.file_path):
            df = load_csv(dataset.file_path)
            target_col = df.columns[-1]
        else:
            raise HTTPException(status_code=400, detail="Cannot determine target column")

    X, y, feat_names = _load_data(dataset, target_col, req.max_samples)
    if feature_names:
        feat_names = feature_names

    if scaler is not None:
        X = scaler.transform(X)

    # --- SHAP ---
    if req.method == "shap":
        try:
            import shap
            import numpy as np

            # Choose explainer based on model type
            model_type = type(model).__name__.lower()
            if any(t in model_type for t in ["forest", "xgb", "gradient", "lgb", "cat"]):
                explainer = shap.TreeExplainer(model)
                shap_values = explainer.shap_values(X)
            else:
                explainer = shap.KernelExplainer(
                    model.predict_proba if hasattr(model, "predict_proba") else model.predict,
                    shap.sample(X, min(50, len(X)))
                )
                shap_values = explainer.shap_values(X, nsamples=50)

            # Flatten multi-class shap (take class 1 or mean)
            if isinstance(shap_values, list):
                sv = np.abs(shap_values[1]) if len(shap_values) > 1 else np.abs(shap_values[0])
            else:
                sv = np.abs(shap_values)

            mean_shap = sv.mean(axis=0).tolist()
            names = feat_names or [f"feature_{i}" for i in range(len(mean_shap))]

            feature_shap = sorted(
                [{"feature": n, "mean_abs_shap": round(v, 6)}
                 for n, v in zip(names, mean_shap)],
                key=lambda x: x["mean_abs_shap"], reverse=True
            )[:30]

            # Sample-level explanations for first 10 samples
            sample_explanations = []
            for i in range(min(10, len(X))):
                if isinstance(shap_values, list):
                    sv_i = shap_values[1][i] if len(shap_values) > 1 else shap_values[0][i]
                else:
                    sv_i = shap_values[i]
                sample_explanations.append({
                    "sample_index": i,
                    "prediction": int(model.predict(X[i:i+1])[0]),
                    "shap_values": [
                        {"feature": names[j], "value": round(float(sv_i[j]), 6)}
                        for j in range(min(len(names), len(sv_i)))
                    ],
                })

            return {
                "method": "shap",
                "model_id": req.model_id,
                "model_name": model_version.name,
                "n_samples": len(X),
                "feature_importance": feature_shap,
                "sample_explanations": sample_explanations,
            }
        except Exception as e:
            logger.warning(f"SHAP failed: {e}, falling back to feature_importance")
            return explain_model(
                ExplainRequest(model_id=req.model_id, method="feature_importance"),
                db, current_user
            )

    # --- LIME ---
    if req.method == "lime":
        try:
            import lime.lime_tabular
            import numpy as np

            names = feat_names or [f"feature_{i}" for i in range(X.shape[1])]
            explainer = lime.lime_tabular.LimeTabularExplainer(
                X,
                feature_names=names,
                class_names=["class_0", "class_1"],
                mode="classification" if task_type == "classification" else "regression",
            )

            sample_explanations = []
            predict_fn = (model.predict_proba if hasattr(model, "predict_proba")
                          else lambda x: model.predict(x).reshape(-1, 1))

            for i in range(min(5, len(X))):
                exp = explainer.explain_instance(X[i], predict_fn, num_features=10)
                sample_explanations.append({
                    "sample_index": i,
                    "explanation": [
                        {"feature": f, "weight": round(w, 6)}
                        for f, w in exp.as_list()
                    ],
                })

            return {
                "method": "lime",
                "model_id": req.model_id,
                "model_name": model_version.name,
                "n_samples": len(X),
                "sample_explanations": sample_explanations,
            }
        except ImportError:
            raise HTTPException(status_code=501, detail="lime not installed. pip install lime")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"LIME failed: {e}")

    raise HTTPException(status_code=400, detail=f"Unknown method: {req.method}. Use shap|lime|feature_importance")


@router.get("/models/{model_id}/feature-importance")
def feature_importance(
    model_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Quick endpoint for feature importance without needing a dataset."""
    return explain_model(
        ExplainRequest(model_id=model_id, method="feature_importance"),
        db, current_user
    )
