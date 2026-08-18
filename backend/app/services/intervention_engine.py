"""
Intervention recommender + scoring engine.
Maps contributing factors → candidate interventions.
Ranks by cost-effectiveness: cost_per_impact = cost / (impact * severity_score).
Lower cost_per_impact = better value.
"""
from sqlalchemy.orm import Session
from app.models import Cluster, Intervention


# ---------------------------------------------------------------------------
# Intervention lookup table (factor → candidate fixes)
# Cost in INR, impact as fractional severity reduction (0–1)
# ---------------------------------------------------------------------------
INTERVENTION_MAP = {
    "over_speeding": [
        {
            "type": "speed_breaker",
            "name": "Speed Breaker Installation",
            "description": "Thermoplastic speed humps at 50m intervals. Low cost, immediate deterrent.",
            "cost": 15000,
            "impact": 0.25,
            "feasibility": 0.95,
            "implementation_weeks": 2,
            "category": "infrastructure",
        },
        {
            "type": "speed_camera",
            "name": "Automated Speed Camera",
            "description": "ANPR camera with real-time enforcement. High deterrent value on highways.",
            "cost": 250000,
            "impact": 0.40,
            "feasibility": 0.70,
            "implementation_weeks": 12,
            "category": "enforcement",
        },
        {
            "type": "rumble_strips",
            "name": "Rumble Strip Installation",
            "description": "Transverse rumble strips before intersections. Low cost, tactile warning.",
            "cost": 40000,
            "impact": 0.20,
            "feasibility": 0.90,
            "implementation_weeks": 3,
            "category": "infrastructure",
        },
        {
            "type": "variable_speed_signs",
            "name": "Variable Speed Limit Signs",
            "description": "Electronic signs adjusting speed limits based on weather/time.",
            "cost": 180000,
            "impact": 0.22,
            "feasibility": 0.65,
            "implementation_weeks": 8,
            "category": "technology",
        },
    ],
    "poor_lighting": [
        {
            "type": "streetlight_install",
            "name": "LED Street Light Installation",
            "description": "Solar-powered LED streetlights at 30m intervals. Eliminates lighting deficit.",
            "cost": 60000,
            "impact": 0.30,
            "feasibility": 0.88,
            "implementation_weeks": 6,
            "category": "infrastructure",
        },
        {
            "type": "reflective_road_marking",
            "name": "Retroreflective Road Markings",
            "description": "High-visibility lane markings and cat-eyes for night guidance.",
            "cost": 25000,
            "impact": 0.18,
            "feasibility": 0.95,
            "implementation_weeks": 2,
            "category": "infrastructure",
        },
    ],
    "school_zone_risk": [
        {
            "type": "school_zone_signage",
            "name": "School Zone Signage & Markings",
            "description": "Speed limit boards (30 kmph), school ahead warnings, painted zones.",
            "cost": 20000,
            "impact": 0.20,
            "feasibility": 0.95,
            "implementation_weeks": 1,
            "category": "signage",
        },
        {
            "type": "pedestrian_crossing",
            "name": "Pedestrian Crossing with Refuge Island",
            "description": "Zebra crossing with median refuge island. Critical near schools.",
            "cost": 80000,
            "impact": 0.35,
            "feasibility": 0.80,
            "implementation_weeks": 4,
            "category": "infrastructure",
        },
        {
            "type": "school_safety_patrol",
            "name": "School Safety Marshal Program",
            "description": "Trained marshals at peak hours (8-9am, 3-4pm). Behavioral intervention.",
            "cost": 36000,
            "impact": 0.28,
            "feasibility": 0.85,
            "implementation_weeks": 2,
            "category": "enforcement",
        },
    ],
    "missing_signage": [
        {
            "type": "warning_signage",
            "name": "Warning & Regulatory Signage",
            "description": "IRC-standard warning signs: curves, pedestrians, speed limits.",
            "cost": 10000,
            "impact": 0.15,
            "feasibility": 0.98,
            "implementation_weeks": 1,
            "category": "signage",
        },
        {
            "type": "traffic_signal_install",
            "name": "Traffic Signal Installation",
            "description": "3-phase traffic signal with pedestrian phase at intersection.",
            "cost": 500000,
            "impact": 0.45,
            "feasibility": 0.60,
            "implementation_weeks": 16,
            "category": "infrastructure",
        },
    ],
    "weather_related": [
        {
            "type": "anti_skid_surfacing",
            "name": "Anti-Skid Road Surfacing",
            "description": "Textured bituminous surface for improved wet-weather grip.",
            "cost": 300000,
            "impact": 0.30,
            "feasibility": 0.70,
            "implementation_weeks": 8,
            "category": "infrastructure",
        },
        {
            "type": "drainage_improvement",
            "name": "Road Drainage Improvement",
            "description": "Lateral drainage channels to eliminate water pooling on carriageway.",
            "cost": 120000,
            "impact": 0.22,
            "feasibility": 0.80,
            "implementation_weeks": 6,
            "category": "infrastructure",
        },
        {
            "type": "weather_advisory_board",
            "name": "Dynamic Weather Advisory Sign",
            "description": "VMS board showing real-time weather hazard warnings.",
            "cost": 150000,
            "impact": 0.15,
            "feasibility": 0.75,
            "implementation_weeks": 4,
            "category": "technology",
        },
    ],
    "high_pedestrian_risk": [
        {
            "type": "footpath_construction",
            "name": "Footpath & Sidewalk Construction",
            "description": "Dedicated footpath separating pedestrians from carriageway.",
            "cost": 200000,
            "impact": 0.38,
            "feasibility": 0.65,
            "implementation_weeks": 12,
            "category": "infrastructure",
        },
        {
            "type": "pedestrian_guardrail",
            "name": "Pedestrian Safety Guardrail",
            "description": "Steel guardrail channeling pedestrians to designated crossings.",
            "cost": 45000,
            "impact": 0.22,
            "feasibility": 0.90,
            "implementation_weeks": 3,
            "category": "infrastructure",
        },
    ],
    "recurring_hotspot": [
        {
            "type": "geometric_redesign",
            "name": "Intersection Geometric Redesign",
            "description": "Road geometry correction: turning radius, sight distance, channelization.",
            "cost": 800000,
            "impact": 0.55,
            "feasibility": 0.50,
            "implementation_weeks": 24,
            "category": "infrastructure",
        },
        {
            "type": "enforcement_patrol",
            "name": "Dedicated Traffic Enforcement Patrol",
            "description": "Regular police patrol at peak risk hours at this location.",
            "cost": 50000,
            "impact": 0.20,
            "feasibility": 0.90,
            "implementation_weeks": 1,
            "category": "enforcement",
        },
    ],
}


def generate_interventions(
    factors: list[dict],
    severity_score: float,
    cluster_id: str,
) -> list[dict]:
    """
    Generate candidate interventions for a cluster based on its top factors.
    Ranks by cost_per_impact (lower = better).
    """
    seen_types = set()
    candidates = []

    for factor in factors:
        factor_key = factor.get("factor", "")
        factor_confidence = factor.get("confidence", 0.5)
        interventions = INTERVENTION_MAP.get(factor_key, [])

        for intv in interventions:
            if intv["type"] in seen_types:
                continue
            seen_types.add(intv["type"])

            # Adjust impact by factor confidence
            adjusted_impact = intv["impact"] * factor_confidence
            # Cost-effectiveness: lower = better
            sev = max(severity_score, 1.0)
            cost_per_impact = intv["cost"] / max(adjusted_impact * sev, 0.01)

            candidates.append({
                "cluster_id": cluster_id,
                "intervention_type": intv["type"],
                "name": intv["name"],
                "description": intv["description"],
                "estimated_cost": intv["cost"],
                "estimated_impact": round(adjusted_impact, 3),
                "feasibility_score": intv["feasibility"],
                "cost_per_impact": round(cost_per_impact, 2),
                "implementation_weeks": intv["implementation_weeks"],
                "category": intv["category"],
                "driven_by_factor": factor_key,
                "status": "proposed",
            })

    # Rank by cost_per_impact ascending
    candidates.sort(key=lambda x: x["cost_per_impact"])

    # Add priority rank
    for idx, c in enumerate(candidates):
        c["priority_rank"] = idx + 1

    return candidates


def save_interventions(db: Session, cluster_id: str, interventions: list[dict]) -> None:
    """Persist interventions to DB, replacing existing ones for this cluster."""
    db.query(Intervention).filter(
        Intervention.cluster_id == cluster_id
    ).delete()

    for intv in interventions:
        obj = Intervention(
            cluster_id=cluster_id,
            intervention_type=intv["intervention_type"],
            description=f"{intv['name']} — {intv['description']}",
            estimated_cost=intv["estimated_cost"],
            estimated_impact=intv["estimated_impact"],
            feasibility_score=intv["feasibility_score"],
            cost_per_impact=intv["cost_per_impact"],
            priority_rank=intv["priority_rank"],
            status="proposed",
        )
        db.add(obj)
    db.commit()
