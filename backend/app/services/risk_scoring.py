"""
ML Risk Scoring Service.
Trains a GradientBoostingRegressor on cluster features.
Loads trained model for inference.
Provides feature importances for explainability display.
"""
import os
import json
import logging
import pandas as pd
import numpy as np
import joblib
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, r2_score

logger = logging.getLogger(__name__)

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "risk_model.joblib")
METRICS_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "model_metrics.json")

FEATURES = [
    "incident_count",
    "fatal_ratio",
    "grievous_ratio",
    "minor_ratio",
    "night_incident_ratio",
    "rain_incident_ratio",
    "has_streetlight",
    "has_signage",
    "road_type_encoded",
    "avg_speed_estimate",
    "speed_limit",
    "nearby_school_distance_m",
    "nearby_hospital_distance_m",
    "recurrence_weeks",
]

_model = None
_feature_importances = None
_model_metrics = None


def _load_or_train_model(feature_rows: list[dict] | None = None):
    """Load model from disk or train a fresh one from feature_rows."""
    global _model, _feature_importances, _model_metrics

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)

    if os.path.exists(MODEL_PATH) and feature_rows is None:
        try:
            _model = joblib.load(MODEL_PATH)
            if os.path.exists(METRICS_PATH):
                with open(METRICS_PATH) as f:
                    data = json.load(f)
                    _model_metrics = data.get("metrics")
                    _feature_importances = data.get("feature_importances")
            logger.info("ML risk model loaded from disk.")
            return
        except Exception as e:
            logger.warning(f"Failed to load model: {e}. Will train fresh.")

    if not feature_rows:
        logger.warning("No feature rows provided; using synthetic training data.")
        feature_rows = _generate_synthetic_training_data()

    df = pd.DataFrame(feature_rows)

    # Ensure all feature columns exist
    for col in FEATURES:
        if col not in df.columns:
            df[col] = 0

    X = df[FEATURES].fillna(0)
    y = df["risk_score"] if "risk_score" in df.columns else _compute_risk_score(df)

    if len(X) < 5:
        # Augment with synthetic data for small datasets
        synthetic = pd.DataFrame(_generate_synthetic_training_data())
        X_syn = synthetic[FEATURES].fillna(0)
        y_syn = synthetic["risk_score"]
        X = pd.concat([X, X_syn], ignore_index=True)
        y = pd.concat([y, y_syn], ignore_index=True)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    model = GradientBoostingRegressor(
        n_estimators=200,
        max_depth=4,
        learning_rate=0.05,
        random_state=42,
        subsample=0.8,
    )
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    mae = float(mean_absolute_error(y_test, preds))
    r2 = float(r2_score(y_test, preds))

    importances = {
        feat: round(float(imp), 4)
        for feat, imp in zip(FEATURES, model.feature_importances_)
    }
    sorted_importances = dict(sorted(importances.items(), key=lambda x: x[1], reverse=True))

    _model = model
    _model_metrics = {"mae": round(mae, 3), "r2": round(r2, 3), "train_samples": len(X_train), "test_samples": len(X_test)}
    _feature_importances = sorted_importances

    joblib.dump(model, MODEL_PATH)
    with open(METRICS_PATH, "w") as f:
        json.dump({"metrics": _model_metrics, "feature_importances": sorted_importances}, f, indent=2)

    logger.info(f"Risk model trained. MAE={mae:.2f}, R²={r2:.3f}")


def predict_risk(cluster_features: dict) -> float:
    """Predict risk score (0-100) for a cluster."""
    global _model
    if _model is None:
        _load_or_train_model()

    df = pd.DataFrame([cluster_features])
    for col in FEATURES:
        if col not in df.columns:
            df[col] = 0

    score = float(_model.predict(df[FEATURES].fillna(0))[0])
    return round(max(0.0, min(100.0, score)), 2)


def get_model_metrics() -> dict:
    global _model_metrics
    if _model_metrics is None:
        _load_or_train_model()
    return _model_metrics or {}


def get_feature_importances() -> dict:
    global _feature_importances
    if _feature_importances is None:
        _load_or_train_model()
    return _feature_importances or {}


def train_from_features(feature_rows: list[dict]):
    """Retrain model from new cluster feature data."""
    _load_or_train_model(feature_rows)


def _compute_risk_score(df: pd.DataFrame) -> pd.Series:
    """Compute a rule-based risk score for training target."""
    score = (
        df.get("fatal_ratio", 0) * 50 +
        df.get("grievous_ratio", 0) * 20 +
        df.get("night_incident_ratio", 0) * 15 +
        df.get("rain_incident_ratio", 0) * 10 +
        (1 - df.get("has_streetlight", 1)) * 10 +
        (1 - df.get("has_signage", 1)) * 8 +
        df.get("road_type_encoded", 0) * 5
    )
    return score.clip(0, 100)


def _generate_synthetic_training_data(n: int = 300) -> list[dict]:
    """Generate synthetic training data for bootstrapping."""
    import random
    rows = []
    rng = random.Random(42)
    for _ in range(n):
        fatal_r = rng.uniform(0, 0.4)
        grievous_r = rng.uniform(0, 0.5)
        minor_r = max(0, 1 - fatal_r - grievous_r)
        has_light = rng.randint(0, 1)
        has_sign = rng.randint(0, 1)
        road = rng.randint(0, 2)
        night_r = rng.uniform(0.2, 0.8)
        rain_r = rng.uniform(0.1, 0.5)
        speed = rng.uniform(40, 120)
        limit = rng.choice([40, 50, 60, 80])
        recurrence = rng.randint(1, 30)
        n_inc = rng.randint(3, 50)

        risk = (fatal_r * 50 + grievous_r * 20 + night_r * 15 + rain_r * 10
                + (1 - has_light) * 10 + (1 - has_sign) * 8 + road * 5)
        risk = min(100, max(0, risk + rng.gauss(0, 3)))

        rows.append({
            "cluster_id": f"synthetic_{_}",
            "incident_count": n_inc,
            "fatal_ratio": round(fatal_r, 3),
            "grievous_ratio": round(grievous_r, 3),
            "minor_ratio": round(minor_r, 3),
            "night_incident_ratio": round(night_r, 3),
            "rain_incident_ratio": round(rain_r, 3),
            "has_streetlight": has_light,
            "has_signage": has_sign,
            "road_type_encoded": road,
            "avg_speed_estimate": round(speed, 1),
            "speed_limit": limit,
            "nearby_school_distance_m": rng.randint(50, 1000),
            "nearby_hospital_distance_m": rng.randint(200, 2000),
            "recurrence_weeks": recurrence,
            "risk_score": round(risk, 2),
        })
    return rows
