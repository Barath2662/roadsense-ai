from app.models import Cluster, Intervention

def recommend_interventions(cluster_id: str):
    cluster = Cluster.nodes.get_or_none(uid=cluster_id)
    if not cluster:
        return
        
    factors = [f.factor for f in cluster.factors.all()]
    
    # Simple Rule Engine
    recommendations = []
    if "Speeding" in factors:
        recommendations.append({
            "type": "Speed Breakers & Rumble Strips",
            "desc": "Install physical speed calming measures.",
            "cost": 150000,
            "impact": 40.0
        })
    if "Poor Lighting" in factors:
        recommendations.append({
            "type": "High-Mast Lighting",
            "desc": "Install LED street lights.",
            "cost": 500000,
            "impact": 25.0
        })
        
    if not recommendations:
        recommendations.append({
            "type": "Signage & Road Marking",
            "desc": "Enhance visibility.",
            "cost": 50000,
            "impact": 10.0
        })
        
    for r in recommendations:
        summary = f"Proposed {r['type']} with estimated impact of {r['impact']}%"
            
        i = Intervention(
            intervention_type=r["type"],
            description=r["desc"],
            estimated_cost=r["cost"],
            estimated_impact=r["impact"],
            feasibility_score=0.8,
            cost_per_impact=r["cost"] / r["impact"],
            priority_rank=1,
            llm_summary=summary
        ).save()
        cluster.interventions.connect(i)
