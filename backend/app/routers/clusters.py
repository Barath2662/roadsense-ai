from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models import Cluster, ContributingFactor, Intervention

router = APIRouter()


@router.get("/")
async def list_clusters(db: Session = Depends(get_db)):
    """List all clusters with severity + ML risk score + status."""
    clusters = db.query(Cluster).order_by(Cluster.ml_risk_score.desc().nullslast()).all()

    return [
        {
            "id": c.id,
            "centroid_lat": float(c.centroid_lat or 0),
            "centroid_lng": float(c.centroid_lng or 0),
            "radius_m": c.radius_m,
            "incident_count": c.incident_count,
            "severity_score": float(c.severity_score or 0),
            "ml_risk_score": float(c.ml_risk_score or 0),
            "status": c.status,
            "location_name": c.location_name,
            "time_pattern": c.time_pattern,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in clusters
    ]


@router.get("/{cluster_id}")
async def get_cluster(cluster_id: str, db: Session = Depends(get_db)):
    """Full cluster detail: incidents, factors, enrichment data."""
    cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    incidents_data = []
    for link in cluster.incidents:
        i = link.incident
        incidents_data.append({
            "id": i.id,
            "source": i.source,
            "lat": float(i.lat or 0),
            "lng": float(i.lng or 0),
            "occurred_at": i.occurred_at.isoformat() if i.occurred_at else None,
            "severity": i.severity,
            "incident_type": i.incident_type,
            "time_of_day": i.time_of_day,
            "weather_condition": i.weather_condition,
        })

    return {
        "id": cluster.id,
        "centroid_lat": float(cluster.centroid_lat or 0),
        "centroid_lng": float(cluster.centroid_lng or 0),
        "radius_m": cluster.radius_m,
        "incident_count": cluster.incident_count,
        "severity_score": float(cluster.severity_score or 0),
        "ml_risk_score": float(cluster.ml_risk_score or 0),
        "status": cluster.status,
        "location_name": cluster.location_name,
        "time_pattern": cluster.time_pattern,
        "enrichment_data": cluster.enrichment_data,
        "incidents": incidents_data,
        "created_at": cluster.created_at.isoformat() if cluster.created_at else None,
    }


@router.get("/{cluster_id}/factors")
async def get_cluster_factors(cluster_id: str, db: Session = Depends(get_db)):
    """Ranked contributing factors with evidence for a cluster."""
    cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    factors = (
        db.query(ContributingFactor)
        .filter(ContributingFactor.cluster_id == cluster_id)
        .order_by(ContributingFactor.confidence.desc())
        .all()
    )

    return {
        "cluster_id": cluster_id,
        "location_name": cluster.location_name,
        "ml_risk_score": float(cluster.ml_risk_score or 0),
        "factors": [
            {
                "id": f.id,
                "factor": f.factor,
                "label": f.evidence.get("label", f.factor) if f.evidence else f.factor,
                "icon": f.evidence.get("icon", "⚠️") if f.evidence else "⚠️",
                "confidence": float(f.confidence or 0),
                "confidence_pct": float(f.confidence_pct or 0),
                "evidence": f.evidence,
                "description": f.evidence.get("description", "") if f.evidence else "",
                "morth_reference": f.evidence.get("morth_reference", "") if f.evidence else "",
                "llm_explanation": f.llm_explanation,
            }
            for f in factors
        ],
    }


@router.get("/{cluster_id}/interventions")
async def get_cluster_interventions(cluster_id: str, db: Session = Depends(get_db)):
    """Candidate interventions ranked by cost-effectiveness."""
    cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    interventions = (
        db.query(Intervention)
        .filter(Intervention.cluster_id == cluster_id)
        .order_by(Intervention.priority_rank)
        .all()
    )

    return {
        "cluster_id": cluster_id,
        "location_name": cluster.location_name,
        "severity_score": float(cluster.severity_score or 0),
        "interventions": [
            {
                "id": i.id,
                "type": i.intervention_type,
                "description": i.description,
                "estimated_cost": float(i.estimated_cost or 0),
                "estimated_impact": float(i.estimated_impact or 0),
                "estimated_impact_pct": round(float(i.estimated_impact or 0) * 100, 1),
                "feasibility_score": float(i.feasibility_score or 0),
                "cost_per_impact": float(i.cost_per_impact or 0),
                "priority_rank": i.priority_rank,
                "status": i.status,
                "llm_summary": i.llm_summary,
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in interventions
        ],
    }


@router.post("/{cluster_id}/analyze")
async def re_analyze_cluster(
    cluster_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Trigger re-analysis of a cluster with fresh enrichment data."""
    cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    background_tasks.add_task(_run_cluster_analysis, cluster_id)
    return {"status": "analysis_queued", "cluster_id": cluster_id}


@router.get("/{cluster_id}/summary")
async def get_cluster_summary(cluster_id: str, db: Session = Depends(get_db)):
    """Generate (or fetch cached) LLM summary for this cluster."""
    from app.services.llm_service import generate_cluster_summary

    cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    factors = (
        db.query(ContributingFactor)
        .filter(ContributingFactor.cluster_id == cluster_id)
        .order_by(ContributingFactor.confidence.desc())
        .limit(3)
        .all()
    )
    top_intervention = (
        db.query(Intervention)
        .filter(Intervention.cluster_id == cluster_id)
        .order_by(Intervention.priority_rank)
        .first()
    )

    factors_list = [
        {
            "factor": f.factor,
            "label": f.evidence.get("label", f.factor) if f.evidence else f.factor,
            "confidence_pct": float(f.confidence_pct or 0),
        }
        for f in factors
    ]

    intv_dict = None
    if top_intervention:
        intv_parts = (top_intervention.description or "").split(" — ")
        intv_dict = {
            "name": intv_parts[0] if intv_parts else top_intervention.intervention_type,
            "estimated_cost": float(top_intervention.estimated_cost or 0),
            "estimated_impact": float(top_intervention.estimated_impact or 0),
            "implementation_weeks": 4,
        }

    summary = generate_cluster_summary(
        location_name=cluster.location_name or "Unknown Location",
        risk_score=float(cluster.ml_risk_score or cluster.severity_score or 0),
        factors=factors_list,
        top_intervention=intv_dict,
        incident_count=cluster.incident_count or 0,
    )

    return {"cluster_id": cluster_id, "summary": summary}


async def _run_cluster_analysis(cluster_id: str):
    """Background task to re-analyze a cluster."""
    from app.database import SessionLocal
    from app.models import Cluster
    from app.services.enrichment import enrich_cluster
    from app.services.risk_scoring import predict_risk
    from app.services.factor_engine import evaluate_factors, save_factors
    from app.services.intervention_engine import generate_interventions, save_interventions

    db = SessionLocal()
    try:
        cluster = db.query(Cluster).filter(Cluster.id == cluster_id).first()
        if not cluster:
            return

        incidents_list = [ci.incident for ci in cluster.incidents]
        n = len(incidents_list)
        if n == 0:
            return

        enrichment = enrich_cluster(
            float(cluster.centroid_lat), float(cluster.centroid_lng),
            radius_m=int(cluster.radius_m or 500), incidents=incidents_list,
        )
        cluster.enrichment_data = enrichment

        fatal_count = sum(1 for i in incidents_list if i.severity == "fatal")
        grievous_count = sum(1 for i in incidents_list if i.severity == "grievous")
        night_count = sum(1 for i in incidents_list if i.time_of_day == "night")
        rain_count = sum(1 for i in incidents_list if i.weather_condition == "rain")

        features = {
            "incident_count": n,
            "fatal_ratio": fatal_count / n,
            "grievous_ratio": grievous_count / n,
            "minor_ratio": (n - fatal_count - grievous_count) / n,
            "night_incident_ratio": night_count / n,
            "rain_incident_ratio": rain_count / n,
            "has_streetlight": int(enrichment.get("has_streetlight", False)),
            "has_signage": int(enrichment.get("has_signage", False)),
            "road_type_encoded": {"highway": 2, "arterial": 1, "local": 0}.get(
                enrichment.get("road_type", "local"), 0
            ),
            "avg_speed_estimate": enrichment.get("avg_speed_estimate", 65),
            "speed_limit": enrichment.get("speed_limit", 50),
            "nearby_school_distance_m": enrichment.get("nearby_school_distance_m", 500),
            "nearby_hospital_distance_m": enrichment.get("nearby_hospital_distance_m", 1000),
            "recurrence_weeks": 15,
            **enrichment,
        }

        ml_score = predict_risk(features)
        cluster.ml_risk_score = ml_score

        sev_weights = {"fatal": 5, "grievous": 2, "minor": 1, "near_miss": 0.5}
        cluster.severity_score = sum(sev_weights.get(i.severity, 1) for i in incidents_list)

        db.flush()

        factors = evaluate_factors({**features, **enrichment})
        save_factors(db, cluster.id, factors)

        interventions = generate_interventions(factors, float(cluster.severity_score), cluster.id)
        save_interventions(db, cluster.id, interventions)

        cluster.status = "analyzed"
        db.commit()
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"Re-analysis error for {cluster_id}: {e}")
    finally:
        db.close()
