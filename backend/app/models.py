import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Boolean, Numeric, Integer, Text,
    ForeignKey, DateTime, JSON
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from geoalchemy2 import Geography
from app.database import Base


def generate_uuid():
    return str(uuid.uuid4())


def utcnow():
    return datetime.now(timezone.utc)


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    source = Column(String(50), nullable=False)          # police_fir | citizen_report | field_inspection
    location = Column(Geography("POINT", srid=4326), nullable=False)
    occurred_at = Column(DateTime(timezone=True), nullable=False)
    severity = Column(String(20))                        # fatal | grievous | minor | near_miss
    incident_type = Column(String(50))                   # collision | pedestrian | two_wheeler etc.
    raw_notes = Column(Text)
    is_anonymized = Column(Boolean, default=True)
    lat = Column(Numeric(10, 7))
    lng = Column(Numeric(10, 7))
    road_type = Column(String(50))                       # highway | arterial | local
    weather_condition = Column(String(50))               # clear | rain | fog
    time_of_day = Column(String(20))                     # morning | afternoon | evening | night
    created_at = Column(DateTime(timezone=True), default=utcnow)

    cluster_links = relationship("ClusterIncident", back_populates="incident")


class Cluster(Base):
    __tablename__ = "clusters"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    centroid = Column(Geography("POINT", srid=4326))
    centroid_lat = Column(Numeric(10, 7))
    centroid_lng = Column(Numeric(10, 7))
    radius_m = Column(Integer)
    incident_count = Column(Integer)
    severity_score = Column(Numeric)
    ml_risk_score = Column(Numeric)                      # trained model output
    time_pattern = Column(JSON)                          # {peak_hours, peak_days}
    enrichment_data = Column(JSON)                       # weather, OSM, road features
    status = Column(String(30), default="detected")      # detected|analyzed|planned|approved|tracked
    location_name = Column(String(200))
    created_at = Column(DateTime(timezone=True), default=utcnow)

    incidents = relationship("ClusterIncident", back_populates="cluster")
    factors = relationship("ContributingFactor", back_populates="cluster", cascade="all, delete-orphan")
    interventions = relationship("Intervention", back_populates="cluster", cascade="all, delete-orphan")
    effectiveness_logs = relationship("EffectivenessLog", back_populates="cluster")


class ClusterIncident(Base):
    __tablename__ = "cluster_incidents"

    cluster_id = Column(UUID(as_uuid=False), ForeignKey("clusters.id"), primary_key=True)
    incident_id = Column(UUID(as_uuid=False), ForeignKey("incidents.id"), primary_key=True)

    cluster = relationship("Cluster", back_populates="incidents")
    incident = relationship("Incident", back_populates="cluster_links")


class ContributingFactor(Base):
    __tablename__ = "contributing_factors"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    cluster_id = Column(UUID(as_uuid=False), ForeignKey("clusters.id"))
    factor = Column(String(100))
    confidence = Column(Numeric)
    confidence_pct = Column(Numeric)                     # normalized percentage
    evidence = Column(JSON)
    llm_explanation = Column(Text)                       # Ollama-generated readable explanation

    cluster = relationship("Cluster", back_populates="factors")


class Intervention(Base):
    __tablename__ = "interventions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    cluster_id = Column(UUID(as_uuid=False), ForeignKey("clusters.id"))
    intervention_type = Column(String(100))
    description = Column(Text)
    estimated_cost = Column(Numeric)
    estimated_impact = Column(Numeric)                   # predicted % severity reduction
    feasibility_score = Column(Numeric)
    cost_per_impact = Column(Numeric)
    priority_rank = Column(Integer)
    status = Column(String(30), default="proposed")      # proposed|approved|rejected|implemented
    llm_summary = Column(Text)                           # Ollama-generated coordinator summary
    created_at = Column(DateTime(timezone=True), default=utcnow)

    cluster = relationship("Cluster", back_populates="interventions")
    approvals = relationship("Approval", back_populates="intervention", cascade="all, delete-orphan")


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    intervention_id = Column(UUID(as_uuid=False), ForeignKey("interventions.id"))
    approver_name = Column(String(100))
    decision = Column(String(20))                        # approved | rejected
    notes = Column(Text)
    decided_at = Column(DateTime(timezone=True), default=utcnow)

    intervention = relationship("Intervention", back_populates="approvals")


class EffectivenessLog(Base):
    __tablename__ = "effectiveness_log"

    id = Column(UUID(as_uuid=False), primary_key=True, default=generate_uuid)
    cluster_id = Column(UUID(as_uuid=False), ForeignKey("clusters.id"))
    intervention_id = Column(UUID(as_uuid=False), ForeignKey("interventions.id"), nullable=True)
    measured_at = Column(DateTime(timezone=True), default=utcnow)
    severity_score_before = Column(Numeric)
    severity_score_after = Column(Numeric)
    projected_reduction_pct = Column(Numeric)
    notes = Column(Text)

    cluster = relationship("Cluster", back_populates="effectiveness_logs")
