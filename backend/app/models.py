import uuid
from datetime import datetime, timezone
from neomodel import (
    StructuredNode, StringProperty, BooleanProperty, 
    FloatProperty, IntegerProperty, DateTimeProperty, 
    JSONProperty, RelationshipTo, RelationshipFrom
)

def generate_uuid():
    return str(uuid.uuid4())

def utcnow():
    return datetime.now(timezone.utc)

class Incident(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    source = StringProperty(required=True)
    lat = FloatProperty(required=True)
    lng = FloatProperty(required=True)
    occurred_at = DateTimeProperty(default=utcnow)
    severity = StringProperty()
    incident_type = StringProperty()
    raw_notes = StringProperty()
    is_anonymized = BooleanProperty(default=True)
    road_type = StringProperty()
    weather_condition = StringProperty()
    time_of_day = StringProperty()
    created_at = DateTimeProperty(default=utcnow)

    # Relationships
    cluster = RelationshipTo("Cluster", "BELONGS_TO")

class ContributingFactor(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    factor = StringProperty(required=True)
    confidence = FloatProperty()
    confidence_pct = FloatProperty()
    evidence = JSONProperty()
    llm_explanation = StringProperty()

    cluster = RelationshipFrom("Cluster", "HAS_FACTOR")

class Approval(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    approver_name = StringProperty()
    decision = StringProperty()
    notes = StringProperty()
    decided_at = DateTimeProperty(default=utcnow)

    intervention = RelationshipFrom("Intervention", "HAS_APPROVAL")

class Intervention(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    intervention_type = StringProperty(required=True)
    description = StringProperty()
    estimated_cost = FloatProperty()
    estimated_impact = FloatProperty()
    feasibility_score = FloatProperty()
    cost_per_impact = FloatProperty()
    priority_rank = IntegerProperty()
    status = StringProperty(default="proposed")
    llm_summary = StringProperty()
    created_at = DateTimeProperty(default=utcnow)

    cluster = RelationshipFrom("Cluster", "HAS_INTERVENTION")
    approvals = RelationshipTo("Approval", "HAS_APPROVAL")

class EffectivenessLog(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    measured_at = DateTimeProperty(default=utcnow)
    severity_score_before = FloatProperty()
    severity_score_after = FloatProperty()
    projected_reduction_pct = FloatProperty()
    notes = StringProperty()
    intervention_id = StringProperty() # Store the ID reference directly

    cluster = RelationshipFrom("Cluster", "HAS_LOG")

class Cluster(StructuredNode):
    uid = StringProperty(unique_index=True, default=generate_uuid)
    centroid_lat = FloatProperty(required=True)
    centroid_lng = FloatProperty(required=True)
    radius_m = IntegerProperty()
    incident_count = IntegerProperty(default=0)
    severity_score = FloatProperty(default=0.0)
    ml_risk_score = FloatProperty()
    time_pattern = JSONProperty()
    enrichment_data = JSONProperty()
    status = StringProperty(default="detected")
    location_name = StringProperty()
    created_at = DateTimeProperty(default=utcnow)

    # Relationships
    incidents = RelationshipFrom("Incident", "BELONGS_TO")
    factors = RelationshipTo("ContributingFactor", "HAS_FACTOR")
    interventions = RelationshipTo("Intervention", "HAS_INTERVENTION")
    effectiveness_logs = RelationshipTo("EffectivenessLog", "HAS_LOG")
