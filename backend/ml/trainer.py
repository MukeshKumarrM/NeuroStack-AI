"""
Core ML training service.
Supports sklearn, XGBoost, and simulated deep learning runs.
In production, heavy jobs should be dispatched to Celery workers.
"""
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor, GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.svm import SVC
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (
    accuracy_score, f1_score, precision_score, recall_score,
    roc_auc_score, mean_squared_error, r2_score
)
import joblib
import os
import io
from typing import Dict, Any, Tuple, Optional

try:
    import xgboost as xgb
    XGB_AVAILABLE = True
except ImportError:
    XGB_AVAILABLE = False

try:
    import lightgbm as lgb
    LGB_AVAILABLE = True
except ImportError:
    LGB_AVAILABLE = False

try:
    from catboost import CatBoostClassifier, CatBoostRegressor
    CATBOOST_AVAILABLE = True
except ImportError:
    CATBOOST_AVAILABLE = False



CLASSIFIERS = {
    "random_forest": lambda hp: RandomForestClassifier(
        n_estimators=hp.get("n_estimators", 100),
        max_depth=hp.get("max_depth", None),
        random_state=42, n_jobs=-1
    ),
    "xgboost": lambda hp: xgb.XGBClassifier(
        n_estimators=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        max_depth=hp.get("max_depth", 6),
        random_state=42, eval_metric="logloss", verbosity=0
    ) if XGB_AVAILABLE else RandomForestClassifier(random_state=42),
    "logistic_regression": lambda hp: LogisticRegression(
        C=hp.get("C", 1.0), max_iter=hp.get("max_iter", 1000), random_state=42
    ),
    "svm": lambda hp: SVC(
        C=hp.get("C", 1.0), kernel=hp.get("kernel", "rbf"),
        probability=True, random_state=42
    ),
    "mlp": lambda hp: MLPClassifier(
        hidden_layer_sizes=tuple(hp.get("hidden_layers", [128, 64])),
        learning_rate_init=hp.get("learning_rate", 0.001),
        max_iter=hp.get("epochs", 200), random_state=42
    ),
    "lightgbm": lambda hp: lgb.LGBMClassifier(
        n_estimators=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        max_depth=hp.get("max_depth", -1),
        random_state=42, verbose=-1
    ) if LGB_AVAILABLE else RandomForestClassifier(random_state=42),
    "catboost": lambda hp: CatBoostClassifier(
        iterations=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        depth=hp.get("max_depth", 6),
        random_seed=42, verbose=0
    ) if CATBOOST_AVAILABLE else RandomForestClassifier(random_state=42),
    "gradient_boosting": lambda hp: GradientBoostingClassifier(
        n_estimators=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        random_state=42
    ),
}

REGRESSORS = {
    "linear_regression": lambda hp: LinearRegression(),
    "random_forest_regressor": lambda hp: RandomForestRegressor(
        n_estimators=hp.get("n_estimators", 100), random_state=42, n_jobs=-1
    ),
    "lightgbm_regressor": lambda hp: lgb.LGBMRegressor(
        n_estimators=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        random_state=42, verbose=-1
    ) if LGB_AVAILABLE else RandomForestRegressor(random_state=42),
    "catboost_regressor": lambda hp: CatBoostRegressor(
        iterations=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        random_seed=42, verbose=0
    ) if CATBOOST_AVAILABLE else RandomForestRegressor(random_state=42),
    "xgboost_regressor": lambda hp: xgb.XGBRegressor(
        n_estimators=hp.get("n_estimators", 100),
        learning_rate=hp.get("learning_rate", 0.1),
        random_state=42, verbosity=0
    ) if XGB_AVAILABLE else RandomForestRegressor(random_state=42),
}


def load_csv(file_path_or_bytes) -> pd.DataFrame:
    if isinstance(file_path_or_bytes, bytes):
        return pd.read_csv(io.StringIO(file_path_or_bytes.decode("utf-8", errors="replace")))
    return pd.read_csv(file_path_or_bytes)


def preprocess(df: pd.DataFrame, target_col: str, feature_cols: Optional[list] = None
               ) -> Tuple[np.ndarray, np.ndarray, list]:
    df = df.dropna(subset=[target_col])

    if feature_cols:
        X_df = df[feature_cols]
    else:
        X_df = df.drop(columns=[target_col])

    # Encode categoricals
    for col in X_df.select_dtypes(include=["object"]).columns:
        le = LabelEncoder()
        X_df[col] = X_df[col].astype(str)
        X_df[col] = le.fit_transform(X_df[col])

    X_df = X_df.fillna(X_df.median(numeric_only=True))

    y = df[target_col]
    if y.dtype == "object":
        le = LabelEncoder()
        y = le.fit_transform(y.astype(str))

    return X_df.values, np.array(y), list(X_df.columns)


def train_classifier(algorithm: str, X: np.ndarray, y: np.ndarray,
                     hyperparameters: Dict[str, Any], test_size: float = 0.2) -> Dict[str, Any]:
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)

    scaler = StandardScaler()
    X_train = scaler.fit_transform(X_train)
    X_test = scaler.transform(X_test)

    model_fn = CLASSIFIERS.get(algorithm, CLASSIFIERS["random_forest"])
    model = model_fn(hyperparameters)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_prob = model.predict_proba(X_test) if hasattr(model, "predict_proba") else None

    metrics: Dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "precision": round(float(precision_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, average="weighted", zero_division=0)), 4),
    }

    if y_prob is not None:
        try:
            if y_prob.shape[1] == 2:
                metrics["roc_auc"] = round(float(roc_auc_score(y_test, y_prob[:, 1])), 4)
            else:
                metrics["roc_auc"] = round(float(roc_auc_score(y_test, y_prob, multi_class="ovr")), 4)
        except Exception:
            pass

    return {"model": model, "scaler": scaler, "metrics": metrics}


def train_regressor(algorithm: str, X: np.ndarray, y: np.ndarray,
                    hyperparameters: Dict[str, Any], test_size: float = 0.2) -> Dict[str, Any]:
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)

    scaler = StandardScaler()
    X_train = scaler.fit_transform(X_train)
    X_test = scaler.transform(X_test)

    model_fn = REGRESSORS.get(algorithm, REGRESSORS["linear_regression"])
    model = model_fn(hyperparameters)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    mse = mean_squared_error(y_test, y_pred)

    metrics = {
        "r2_score": round(float(r2_score(y_test, y_pred)), 4),
        "mse": round(float(mse), 4),
        "rmse": round(float(np.sqrt(mse)), 4),
        "mae": round(float(np.mean(np.abs(y_test - y_pred))), 4),
    }
    return {"model": model, "scaler": scaler, "metrics": metrics}


def save_model(model_obj: Any, path: str) -> int:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump(model_obj, path)
    return os.path.getsize(path)


def load_model(path: str) -> Any:
    return joblib.load(path)
