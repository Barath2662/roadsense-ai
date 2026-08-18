"""
Rule-based contributing factor engine.
Explains WHY the ML model scored a cluster high.
Each rule outputs: factor name, confidence score, evidence fields that triggered it.
Grounded in real MoRTH cause distribution (70% over-speeding, etc.)
"""
from typing import Optional
from sqlalchemy.orm import Session
from app.models import Cluster, ContributingFactor


# ---------------------------------------------------------------------------
# Factor Rules — transparent, auditable, based on real MoRTH data
# ---------------------------------------------------------------------------
FACTOR_RULES = [
    {
        "factor": "over_speeding",
        "label": "Over Speeding",
        "icon": "🚗",
        "condition": lambda c: (
            c.get("avg_speed_estimate", 0) > c.get("speed_limit", 50) * 1.15
            or c.get("road_type") == "highway"
        ),
        "base_confidence": 0.72,
        "evidence_fields": ["road_type", "avg_speed_estimate", "speed_limit"],
        "description": "Speed significantly exceeds legal limit on this road segment",
        "morth_reference": "MoRTH 2024: Over-speeding accounts for ~70% of road fatalities",
    },
    {
        "factor": "poor_lighting",
        "label": "Poor / No Lighting",
        "icon": "🌙",
        "condition": lambda c: (
            c.get("night_incident_ratio", 0) > 0.45
            and not c.get("has_streetlight", True)
        ),
        "base_confidence": 0.65,
        "evidence_fields": ["night_incident_ratio", "has_streetlight", "streetlamp_count"],
        "description": "High proportion of night incidents with inadequate street lighting",
        "morth_reference": "Night incidents are 3x more fatal than daytime (MoRTH 2024)",
    },
    {
        "factor": "school_zone_risk",
        "label": "School / Hospital Zone Risk",
        "icon": "🏫",
        "condition": lambda c: (
            c.get("nearby_school_distance_m", 9999) < 300
            or c.get("nearby_hospital_distance_m", 9999) < 400
        ),
        "base_confidence": 0.60,
        "evidence_fields": ["nearby_school_distance_m", "nearby_hospital_distance_m", "school_count"],
        "description": "Cluster is within dangerous proximity of school or hospital — vulnerable users at high risk",
        "morth_reference": "School zones require 30 kmph limits per IRC:99 guidelines",
    },
    {
        "factor": "missing_signage",
        "label": "Missing / Inadequate Signage",
        "icon": "🚦",
        "condition": lambda c: (
            not c.get("has_signage", True)
            and not c.get("has_traffic_signals", True)
        ),
        "base_confidence": 0.55,
        "evidence_fields": ["has_signage", "has_traffic_signals", "road_type"],
        "description": "No traffic signs or signals detected — high risk of confusion and collisions",
        "morth_reference": "Missing signage cited in 42% of intersection accidents (MoRTH 2024)",
    },
    {
        "factor": "weather_related",
        "label": "Adverse Weather Conditions",
        "icon": "🌧️",
        "condition": lambda c: c.get("rain_incident_ratio", 0) > 0.35,
        "base_confidence": 0.50,
        "evidence_fields": ["rain_incident_ratio", "weather_description", "precipitation_mm"],
        "description": "Significant rain-associated incidents — road surface and visibility are key risks",
        "morth_reference": "Wet roads increase stopping distance by 3x (MoRTH safety guidelines)",
    },
    {
        "factor": "high_pedestrian_risk",
        "label": "High Pedestrian / Two-Wheeler Exposure",
        "icon": "🚶",
        "condition": lambda c: (
            c.get("pedestrian_ratio", 0) > 0.3
            or (c.get("nearby_school_distance_m", 9999) < 400
                and c.get("has_signage", True) is False)
        ),
        "base_confidence": 0.48,
        "evidence_fields": ["pedestrian_ratio", "nearby_school_distance_m"],
        "description": "Elevated pedestrian or two-wheeler accident share — infrastructure lacks protection",
        "morth_reference": "Two-wheelers and pedestrians account for 55% of road deaths (MoRTH 2024)",
    },
    {
        "factor": "recurring_hotspot",
        "label": "Recurring Hotspot (Chronic)",
        "icon": "🔁",
        "condition": lambda c: c.get("recurrence_weeks", 0) > 20,
        "base_confidence": 0.68,
        "evidence_fields": ["recurrence_weeks", "incident_count"],
        "description": "This location has shown consistent accident recurrence across many weeks — systemic infrastructure issue",
        "morth_reference": "Recurrence > 20 weeks indicates chronic infrastructure failure",
    },
]


def evaluate_factors(cluster_features: dict) -> list[dict]:
    """
    Evaluate all factor rules against cluster features.
    Returns ranked list of fired factors with confidence + evidence.
    """
    fired = []
    for rule in FACTOR_RULES:
        try:
            if rule["condition"](cluster_features):
                # Boost confidence based on severity
                confidence = rule["base_confidence"]
                if cluster_features.get("fatal_ratio", 0) > 0.2:
                    confidence = min(0.98, confidence + 0.1)
                if cluster_features.get("incident_count", 0) > 20:
                    confidence = min(0.98, confidence + 0.05)

                # Collect evidence values
                evidence = {}
                for field in rule["evidence_fields"]:
                    if field in cluster_features:
                        evidence[field] = cluster_features[field]

                fired.append({
                    "factor": rule["factor"],
                    "label": rule["label"],
                    "icon": rule["icon"],
                    "confidence": round(confidence, 3),
                    "evidence": evidence,
                    "description": rule["description"],
                    "morth_reference": rule["morth_reference"],
                })
        except Exception:
            continue

    # Sort by confidence descending
    fired.sort(key=lambda x: x["confidence"], reverse=True)

    # Normalize confidences to percentages (sum = 100)
    total_conf = sum(f["confidence"] for f in fired)
    if total_conf > 0:
        for f in fired:
            f["confidence_pct"] = round(f["confidence"] / total_conf * 100, 1)
    else:
        for f in fired:
            f["confidence_pct"] = 0.0

    return fired


def save_factors(db: Session, cluster_id: str, factors: list[dict]) -> None:
    """Persist evaluated factors to DB, replacing any existing ones."""
    db.query(ContributingFactor).filter(
        ContributingFactor.cluster_id == cluster_id
    ).delete()

    for f in factors:
        cf = ContributingFactor(
            cluster_id=cluster_id,
            factor=f["factor"],
            confidence=f["confidence"],
            confidence_pct=f.get("confidence_pct", 0),
            evidence={
                **f.get("evidence", {}),
                "label": f["label"],
                "icon": f["icon"],
                "description": f["description"],
                "morth_reference": f["morth_reference"],
            },
        )
        db.add(cf)
    db.commit()
