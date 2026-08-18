from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import Cluster, Incident, Intervention, EffectivenessLog
from app.services.risk_scoring import get_model_metrics, get_feature_importances

router = APIRouter()


@router.get("/dashboard")
async def dashboard_summary(db: Session = Depends(get_db)):
    """Aggregate stats for the overview dashboard."""
    total_incidents = db.query(Incident).count()
    total_clusters = db.query(Cluster).count()

    by_status = (
        db.query(Cluster.status, func.count(Cluster.id))
        .group_by(Cluster.status)
        .all()
    )
    status_map = {s: c for s, c in by_status}

    approved_interventions = (
        db.query(Intervention).filter(Intervention.status == "approved").count()
    )
    proposed_interventions = (
        db.query(Intervention).filter(Intervention.status == "proposed").count()
    )
    implemented_interventions = (
        db.query(Intervention).filter(Intervention.status == "implemented").count()
    )

    # Total projected cost of approved interventions
    approved_cost = (
        db.query(func.sum(Intervention.estimated_cost))
        .filter(Intervention.status == "approved")
        .scalar()
    ) or 0

    # Projected severity reduction from approved interventions
    approved_impact = (
        db.query(func.avg(Intervention.estimated_impact))
        .filter(Intervention.status == "approved")
        .scalar()
    ) or 0

    # Avg ML risk score
    avg_risk = (
        db.query(func.avg(Cluster.ml_risk_score)).scalar()
    ) or 0

    # Critical clusters (ml_risk_score > 60)
    critical_clusters = (
        db.query(Cluster).filter(Cluster.ml_risk_score > 60).count()
    )

    # Total effectiveness logs
    eff_logs = db.query(EffectivenessLog).count()
    avg_reduction = (
        db.query(func.avg(EffectivenessLog.projected_reduction_pct)).scalar()
    ) or 0

    # Estimated lives saved (rough: 485/day India-wide → per-cluster proportional)
    # Based on MoRTH: 1,77,175 deaths in 2024 from ~4.87L accidents = 36.3 deaths/100 accidents
    total_severity = (
        db.query(func.sum(Cluster.severity_score)).scalar()
    ) or 1

    return {
        "total_incidents": total_incidents,
        "total_clusters": total_clusters,
        "critical_clusters": critical_clusters,
        "cluster_status": status_map,
        "interventions": {
            "proposed": proposed_interventions,
            "approved": approved_interventions,
            "implemented": implemented_interventions,
        },
        "approved_intervention_cost_inr": float(approved_cost),
        "avg_projected_impact_pct": round(float(approved_impact) * 100, 1),
        "avg_ml_risk_score": round(float(avg_risk), 1),
        "effectiveness_logs": eff_logs,
        "avg_severity_reduction_pct": round(float(avg_reduction), 1),
        # Business impact stats (MoRTH-grounded)
        "india_daily_deaths": 485,
        "crash_severity_2024": 36.3,  # deaths per 100 accidents
        "platform_coverage_note": "Chennai metro area — 6 identified blackspot zones",
    }


@router.get("/ml-metrics")
async def ml_metrics():
    """ML model performance metrics (MAE, R², feature importances)."""
    metrics = get_model_metrics()
    importances = get_feature_importances()

    # Human-readable feature names
    feature_labels = {
        "incident_count": "Incident Count",
        "fatal_ratio": "Fatal Incident Ratio",
        "grievous_ratio": "Grievous Injury Ratio",
        "minor_ratio": "Minor Incident Ratio",
        "night_incident_ratio": "Night Incident Ratio",
        "rain_incident_ratio": "Rain/Wet Condition Ratio",
        "has_streetlight": "Has Street Lighting",
        "has_signage": "Has Traffic Signage",
        "road_type_encoded": "Road Type (Highway=2/Arterial=1/Local=0)",
        "avg_speed_estimate": "Avg Speed Estimate (km/h)",
        "speed_limit": "Posted Speed Limit (km/h)",
        "nearby_school_distance_m": "Nearest School Distance (m)",
        "nearby_hospital_distance_m": "Nearest Hospital Distance (m)",
        "recurrence_weeks": "Recurrence (weeks active)",
    }

    importances_labeled = [
        {
            "feature": k,
            "label": feature_labels.get(k, k),
            "importance": v,
            "importance_pct": round(v * 100, 1),
        }
        for k, v in importances.items()
    ]

    return {
        "model_type": "GradientBoostingRegressor",
        "metrics": metrics,
        "feature_importances": importances_labeled,
        "model_description": (
            "Trained on cluster-level features derived from real incident data. "
            "Predicts a risk score (0-100) per cluster. "
            "The rule engine provides transparent explanations for each score."
        ),
    }


@router.get("/effectiveness")
async def effectiveness_history(db: Session = Depends(get_db)):
    """All effectiveness simulation logs."""
    logs = (
        db.query(EffectivenessLog)
        .order_by(EffectivenessLog.measured_at.desc())
        .limit(50)
        .all()
    )

    result = []
    for log in logs:
        cluster = db.query(Cluster).filter(Cluster.id == log.cluster_id).first()
        result.append({
            "id": log.id,
            "cluster_id": log.cluster_id,
            "location_name": cluster.location_name if cluster else "Unknown",
            "measured_at": log.measured_at.isoformat() if log.measured_at else None,
            "severity_before": float(log.severity_score_before or 0),
            "severity_after": float(log.severity_score_after or 0),
            "reduction_pct": float(log.projected_reduction_pct or 0),
            "notes": log.notes,
        })

    return result


@router.get("/risk-distribution")
async def risk_distribution(db: Session = Depends(get_db)):
    """Risk score distribution across all clusters."""
    clusters = db.query(Cluster).all()

    tiers = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for c in clusters:
        score = float(c.ml_risk_score or 0)
        if score >= 70:
            tiers["critical"] += 1
        elif score >= 50:
            tiers["high"] += 1
        elif score >= 30:
            tiers["medium"] += 1
        else:
            tiers["low"] += 1

    return {
        "distribution": tiers,
        "total": len(clusters),
        "scores": [
            {
                "cluster_id": c.id,
                "location": c.location_name,
                "score": float(c.ml_risk_score or 0),
                "incident_count": c.incident_count,
            }
            for c in sorted(clusters, key=lambda x: float(x.ml_risk_score or 0), reverse=True)
        ],
    }
