from fastapi import APIRouter, HTTPException
from app.models import Cluster, ContributingFactor, Intervention
import json

router = APIRouter()

@router.get("/")
def get_clusters():
    clusters = Cluster.nodes.all()
    data = []
    for c in clusters:
        # Neomodel relationship queries
        factors = c.factors.all()
        interventions = c.interventions.all()
        
        factor_list = [{"factor": f.factor, "confidence_pct": f.confidence_pct} for f in factors]
        
        intervention_list = []
        for i in interventions:
            intervention_list.append({
                "id": i.uid,
                "intervention_type": i.intervention_type,
                "status": i.status,
                "estimated_impact": i.estimated_impact,
                "cost_per_impact": i.cost_per_impact
            })

        data.append({
            "id": c.uid,
            "centroid_lat": c.centroid_lat,
            "centroid_lng": c.centroid_lng,
            "radius_m": c.radius_m,
            "incident_count": c.incident_count,
            "severity_score": c.severity_score,
            "ml_risk_score": c.ml_risk_score,
            "location_name": c.location_name,
            "status": c.status,
            "top_factors": factor_list[:3],
            "recommended_interventions": intervention_list
        })
    return data

@router.get("/{cluster_id}")
def get_cluster(cluster_id: str):
    c = Cluster.nodes.get_or_none(uid=cluster_id)
    if not c:
        raise HTTPException(status_code=404, detail="Cluster not found")
        
    factors = c.factors.all()
    interventions = c.interventions.all()
    
    return {
        "id": c.uid,
        "centroid_lat": c.centroid_lat,
        "centroid_lng": c.centroid_lng,
        "radius_m": c.radius_m,
        "incident_count": c.incident_count,
        "severity_score": c.severity_score,
        "ml_risk_score": c.ml_risk_score,
        "location_name": c.location_name,
        "status": c.status,
        "time_pattern": c.time_pattern,
        "factors": [{"factor": f.factor, "confidence_pct": f.confidence_pct, "evidence": f.evidence, "llm_explanation": f.llm_explanation} for f in factors],
        "interventions": [{
            "id": i.uid,
            "intervention_type": i.intervention_type,
            "description": i.description,
            "estimated_cost": i.estimated_cost,
            "estimated_impact": i.estimated_impact,
            "feasibility_score": i.feasibility_score,
            "cost_per_impact": i.cost_per_impact,
            "priority_rank": i.priority_rank,
            "status": i.status,
            "llm_summary": i.llm_summary
        } for i in interventions]
    }
