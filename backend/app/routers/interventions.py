from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.models import Intervention, Approval

router = APIRouter()

class ApprovalRequest(BaseModel):
    approver_name: str
    decision: str
    notes: str

@router.post("/{intervention_id}/approve")
def approve_intervention(intervention_id: str, req: ApprovalRequest):
    intervention = Intervention.nodes.get_or_none(uid=intervention_id)
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")

    approval = Approval(
        approver_name=req.approver_name,
        decision=req.decision,
        notes=req.notes
    ).save()
    
    # Connect approval to intervention
    approval.intervention.connect(intervention)

    intervention.status = req.decision
    intervention.save()

    return {"message": f"Intervention {req.decision}", "status": intervention.status}

class SimulatorRequest(BaseModel):
    interventions_selected: list[str]

@router.post("/simulate")
def simulate_interventions(req: SimulatorRequest):
    selected_ids = req.interventions_selected
    
    # Default 485 deaths/day in India / 100 approx per severity point
    # We'll just return a heuristic based on neomodel lookup
    
    total_cost = 0.0
    total_impact = 0.0
    
    for int_id in selected_ids:
        i = Intervention.nodes.get_or_none(uid=int_id)
        if i:
            total_cost += i.estimated_cost or 0
            total_impact += i.estimated_impact or 0
    
    # Simple heuristic
    lives_saved = int(total_impact * 2.5) 
    
    return {
        "projected_lives_saved": lives_saved,
        "total_estimated_cost": total_cost,
        "overall_severity_reduction": min(total_impact, 100)
    }
