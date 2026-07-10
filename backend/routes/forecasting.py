"""
Time-series forecasting using Prophet and statsmodels.
Supports trend, seasonality, and anomaly detection.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List
from database import get_db
from models.models import User, Dataset
from services.auth import get_current_user
import logging, os, io

router = APIRouter()
logger = logging.getLogger(__name__)


class ForecastRequest(BaseModel):
    dataset_id: str
    date_column: str
    value_column: str
    periods: int = 30
    frequency: str = "D"     # D=daily, W=weekly, M=monthly
    detect_anomalies: bool = True


class AnomalyRequest(BaseModel):
    dataset_id: str
    column: str
    method: str = "iqr"     # iqr | zscore | isolation_forest
    threshold: float = 3.0


def _load_df(dataset: Dataset):
    from ml.trainer import load_csv
    if os.path.exists(dataset.file_path):
        return load_csv(dataset.file_path)
    try:
        from storage.minio_client import get_minio_client
        from config import settings
        mc = get_minio_client()
        resp = mc.get_object(settings.MINIO_BUCKET, dataset.file_path)
        return load_csv(resp.read())
    except Exception as e:
        raise ValueError(f"Cannot load dataset: {e}")


@router.post("/forecast")
def forecast(
    req: ForecastRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dataset = db.query(Dataset).filter(Dataset.id == req.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    try:
        df = _load_df(dataset)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if req.date_column not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{req.date_column}' not found")
    if req.value_column not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{req.value_column}' not found")

    try:
        from prophet import Prophet
        import pandas as pd

        prophet_df = df[[req.date_column, req.value_column]].copy()
        prophet_df.columns = ["ds", "y"]
        prophet_df["ds"] = pd.to_datetime(prophet_df["ds"], errors="coerce")
        prophet_df = prophet_df.dropna(subset=["ds", "y"])
        prophet_df["y"] = pd.to_numeric(prophet_df["y"], errors="coerce")
        prophet_df = prophet_df.dropna()

        if len(prophet_df) < 5:
            raise ValueError("Need at least 5 valid data points for forecasting")

        model = Prophet(
            yearly_seasonality="auto",
            weekly_seasonality="auto",
            daily_seasonality=False,
            interval_width=0.95,
        )
        model.fit(prophet_df)

        future = model.make_future_dataframe(periods=req.periods, freq=req.frequency)
        forecast_df = model.predict(future)

        # Historical data
        history = [
            {"ds": str(row["ds"])[:10], "y": float(row["y"])}
            for _, row in prophet_df.iterrows()
        ]

        # Future forecast
        future_rows = forecast_df.tail(req.periods)
        forecast_data = [
            {
                "ds": str(row["ds"])[:10],
                "yhat": round(float(row["yhat"]), 4),
                "yhat_lower": round(float(row["yhat_lower"]), 4),
                "yhat_upper": round(float(row["yhat_upper"]), 4),
            }
            for _, row in future_rows.iterrows()
        ]

        # Anomaly detection on historical data (where actual >> predicted)
        anomalies = []
        if req.detect_anomalies:
            hist_forecast = forecast_df.head(len(prophet_df))
            for i, (_, frow) in enumerate(hist_forecast.iterrows()):
                if i < len(prophet_df):
                    actual = float(prophet_df.iloc[i]["y"])
                    lower = float(frow["yhat_lower"])
                    upper = float(frow["yhat_upper"])
                    if actual < lower or actual > upper:
                        anomalies.append({
                            "ds": str(frow["ds"])[:10],
                            "actual": round(actual, 4),
                            "expected": round(float(frow["yhat"]), 4),
                            "lower": round(lower, 4),
                            "upper": round(upper, 4),
                        })

        # Trend metrics
        trend_change = float(forecast_df["trend"].iloc[-1] - forecast_df["trend"].iloc[0])
        mean_val = float(prophet_df["y"].mean())

        return {
            "dataset_id": req.dataset_id,
            "date_column": req.date_column,
            "value_column": req.value_column,
            "n_history": len(history),
            "n_forecast": req.periods,
            "history": history[-90:],   # last 90 points for chart
            "forecast": forecast_data,
            "anomalies": anomalies[:20],
            "summary": {
                "mean_historical": round(mean_val, 4),
                "trend_direction": "up" if trend_change > 0 else "down",
                "trend_change_pct": round(trend_change / max(abs(mean_val), 1e-9) * 100, 2),
                "n_anomalies": len(anomalies),
            },
        }

    except ImportError:
        raise HTTPException(status_code=501, detail="Prophet not installed. pip install prophet")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Forecasting failed: {e}")


@router.post("/anomalies")
def detect_anomalies(
    req: AnomalyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Detect anomalies in any numeric column using IQR, Z-score, or Isolation Forest."""
    dataset = db.query(Dataset).filter(Dataset.id == req.dataset_id).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    try:
        df = _load_df(dataset)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if req.column not in df.columns:
        raise HTTPException(status_code=400, detail=f"Column '{req.column}' not found")

    import pandas as pd
    import numpy as np

    series = pd.to_numeric(df[req.column], errors="coerce").dropna()
    if len(series) < 10:
        raise HTTPException(status_code=400, detail="Need at least 10 numeric values")

    anomaly_flags = pd.Series([False] * len(series), index=series.index)

    if req.method == "iqr":
        Q1, Q3 = series.quantile(0.25), series.quantile(0.75)
        IQR = Q3 - Q1
        lower, upper = Q1 - req.threshold * IQR, Q3 + req.threshold * IQR
        anomaly_flags = (series < lower) | (series > upper)

    elif req.method == "zscore":
        z = (series - series.mean()) / series.std()
        anomaly_flags = z.abs() > req.threshold

    elif req.method == "isolation_forest":
        try:
            from sklearn.ensemble import IsolationForest
            clf = IsolationForest(contamination=0.05, random_state=42)
            preds = clf.fit_predict(series.values.reshape(-1, 1))
            anomaly_flags = pd.Series(preds == -1, index=series.index)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Isolation Forest failed: {e}")

    anomaly_indices = series[anomaly_flags].index.tolist()
    anomaly_values = series[anomaly_flags].tolist()

    return {
        "dataset_id": req.dataset_id,
        "column": req.column,
        "method": req.method,
        "n_total": len(series),
        "n_anomalies": int(anomaly_flags.sum()),
        "anomaly_rate": round(float(anomaly_flags.sum()) / len(series) * 100, 2),
        "anomalies": [
            {"index": int(idx), "value": round(float(val), 4)}
            for idx, val in zip(anomaly_indices[:100], anomaly_values[:100])
        ],
        "stats": {
            "mean": round(float(series.mean()), 4),
            "std": round(float(series.std()), 4),
            "min": round(float(series.min()), 4),
            "max": round(float(series.max()), 4),
        },
    }
