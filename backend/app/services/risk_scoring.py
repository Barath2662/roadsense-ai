import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
import joblib
import os
from app.models import Cluster

MODEL_PATH = "ml_models/risk_model.joblib"

def get_training_data():
    clusters = Cluster.nodes.all()
    data = []
    for c in clusters:
        # Features: incident_count, severity_score, radius
        data.append({
            "incident_count": c.incident_count,
            "severity_score": c.severity_score,
            "radius_m": c.radius_m,
            "target_risk": min(c.severity_score / 100.0, 1.0) # Dummy target calculation
        })
    return pd.DataFrame(data)

def train_risk_model():
    os.makedirs("ml_models", exist_ok=True)
    df = get_training_data()
    if len(df) < 10:
        print("Not enough data to train ML model.")
        return
        
    X = df[['incident_count', 'severity_score', 'radius_m']]
    y = df['target_risk']
    
    model = GradientBoostingRegressor(n_estimators=100)
    model.fit(X, y)
    
    joblib.dump(model, MODEL_PATH)
    print("Risk model trained and saved.")

def predict_risk(cluster: Cluster):
    try:
        model = joblib.load(MODEL_PATH)
        X = pd.DataFrame([{
            "incident_count": cluster.incident_count,
            "severity_score": cluster.severity_score,
            "radius_m": cluster.radius_m
        }])
        return float(model.predict(X)[0])
    except FileNotFoundError:
        return 0.5 # Default fallback
