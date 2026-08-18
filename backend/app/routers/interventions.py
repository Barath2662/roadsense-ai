from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone

from app.database import get_db
from app.models import Intervention, Approval, EffectivenessLog, Cluster

router = APIRouter()


class ApprovalRequest(BaseModel):
    approver_name: str = "Coordinator"
    notes: Optional[str] = None


class SimulationRequest(BaseModel):
    intervention_id: str
    confirm: bool = False  # If True, log to effectiveness_log


@router.get("/")
async def list_all_interventions(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List all interventions across all clusters, optionally filtered by status."""
    query = db.query(Intervention)
    if status:
        query = query.filter(Intervention.status == status)

    interventions = query.order_by(Intervention.priority_rank, Intervention.created_at).all()

    result = []
    for i in interventions:
        cluster = db.query(Cluster).filter(Cluster.id == i.cluster_id).first()
        result.append({
            "id": i.id,
            "cluster_id": i.cluster_id,
            "location_name": cluster.location_name if cluster else "Unknown",
            "ml_risk_score": float(cluster.ml_risk_score or 0) if cluster else 0,
            "type": i.intervention_type,
            "description": i.description,
            "estimated_cost": float(i.estimated_cost or 0),
            "estimated_impact": float(i.estimated_impact or 0),
            "estimated_impact_pct": round(float(i.estimated_impact or 0) * 100, 1),
            "feasibility_score": float(i.feasibility_score or 0),
            "cost_per_impact": float(i.cost_per_impact or 0),
            "priority_rank": i.priority_rank,
            "status": i.status,
            "created_at": i.created_at.isoformat() if i.created_at else None,
        })

    return result


@router.post("/{intervention_id}/approve")
async def approve_intervention(
    intervention_id: str,
    request: ApprovalRequest,
    db: Session = Depends(get_db),
):
    """Approve an intervention — human-in-the-loop action."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    intervention.status = "approved"

    approval = Approval(
        intervention_id=intervention_id,
        approver_name=request.approver_name,
        decision="approved",
        notes=request.notes,
    )
    db.add(approval)
    db.commit()

    # Update cluster status
    cluster = db.query(Cluster).filter(Cluster.id == intervention.cluster_id).first()
    if cluster:
        cluster.status = "planned"
        db.commit()

    return {
        "status": "approved",
        "intervention_id": intervention_id,
        "approver": request.approver_name,
        "message": "Intervention approved and added to action plan.",
    }


@router.post("/{intervention_id}/reject")
async def reject_intervention(
    intervention_id: str,
    request: ApprovalRequest,
    db: Session = Depends(get_db),
):
    """Reject an intervention with notes."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    intervention.status = "rejected"

    approval = Approval(
        intervention_id=intervention_id,
        approver_name=request.approver_name,
        decision="rejected",
        notes=request.notes,
    )
    db.add(approval)
    db.commit()

    return {
        "status": "rejected",
        "intervention_id": intervention_id,
        "approver": request.approver_name,
    }


@router.post("/{intervention_id}/implement")
async def mark_implemented(
    intervention_id: str,
    request: ApprovalRequest,
    db: Session = Depends(get_db),
):
    """Mark an approved intervention as implemented."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    if intervention.status != "approved":
        raise HTTPException(status_code=400, detail="Only approved interventions can be marked implemented")

    intervention.status = "implemented"

    cluster = db.query(Cluster).filter(Cluster.id == intervention.cluster_id).first()
    if cluster:
        cluster.status = "tracked"
    db.commit()

    return {"status": "implemented", "intervention_id": intervention_id}


@router.get("/{intervention_id}/simulate")
async def simulate_effectiveness(
    intervention_id: str,
    db: Session = Depends(get_db),
):
    """Simulate before/after effectiveness for an intervention."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    cluster = db.query(Cluster).filter(Cluster.id == intervention.cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    severity_before = float(cluster.severity_score or 0)
    impact_fraction = float(intervention.estimated_impact or 0)
    severity_after = severity_before * (1 - impact_fraction)
    reduction_pct = impact_fraction * 100

    # Life-saving estimate (rough MoRTH-grounded approximation)
    # Avg 1 fatality per 8 fatal-severity incidents
    fatal_factor = 5  # weight given to fatals in severity score
    projected_lives_saved = round((severity_before - severity_after) / fatal_factor / 5, 2)

    cost = float(intervention.estimated_cost or 0)
    cost_per_life = round(cost / max(projected_lives_saved, 0.01), 0) if projected_lives_saved > 0 else None

    return {
        "intervention_id": intervention_id,
        "intervention_type": intervention.intervention_type,
        "description": intervention.description,
        "cluster_id": intervention.cluster_id,
        "location_name": cluster.location_name,
        "severity_before": round(severity_before, 2),
        "severity_after": round(severity_after, 2),
        "reduction_pct": round(reduction_pct, 1),
        "estimated_cost": cost,
        "projected_lives_saved_per_year": max(0, projected_lives_saved),
        "cost_per_life_saved_inr": cost_per_life,
        "ml_risk_score": float(cluster.ml_risk_score or 0),
    }


@router.post("/{intervention_id}/confirm-simulation")
async def confirm_simulation(
    intervention_id: str,
    db: Session = Depends(get_db),
):
    """Log confirmed effectiveness simulation to effectiveness_log."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    cluster = db.query(Cluster).filter(Cluster.id == intervention.cluster_id).first()
    if not cluster:
        raise HTTPException(status_code=404, detail="Cluster not found")

    severity_before = float(cluster.severity_score or 0)
    impact = float(intervention.estimated_impact or 0)
    severity_after = severity_before * (1 - impact)

    log = EffectivenessLog(
        cluster_id=intervention.cluster_id,
        intervention_id=intervention_id,
        severity_score_before=severity_before,
        severity_score_after=round(severity_after, 2),
        projected_reduction_pct=round(impact * 100, 1),
        notes=f"Simulation confirmed for intervention: {intervention.intervention_type}",
    )
    db.add(log)
    db.commit()

    return {
        "logged": True,
        "severity_before": severity_before,
        "severity_after": round(severity_after, 2),
        "reduction_pct": round(impact * 100, 1),
    }
