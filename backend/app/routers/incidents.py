from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional
from datetime import datetime, timezone

from app.database import get_db
from app.models import Incident
from app.services.llm_service import extract_complaint_fields

router = APIRouter()


class IncidentIngest(BaseModel):
    source: str  # police_fir | citizen_report | field_inspection
    lat: float
    lng: float
    occurred_at: Optional[str] = None
    severity: Optional[str] = None
    incident_type: Optional[str] = None
    road_type: Optional[str] = None
    weather_condition: Optional[str] = None
    time_of_day: Optional[str] = None
    raw_notes: Optional[str] = None


class CitizenComplaint(BaseModel):
    complaint_text: str
    lat: Optional[float] = None
    lng: Optional[float] = None


@router.post("/ingest")
async def ingest_incident(data: IncidentIngest, db: Session = Depends(get_db)):
    """Ingest a single structured incident (police FIR, field inspection, etc.)."""
    occurred = datetime.now(timezone.utc)
    if data.occurred_at:
        try:
            occurred = datetime.fromisoformat(data.occurred_at.replace("Z", "+00:00"))
        except Exception:
            pass

    incident = Incident(
        source=data.source,
        location=f"SRID=4326;POINT({data.lng} {data.lat})",
        lat=data.lat,
        lng=data.lng,
        occurred_at=occurred,
        severity=data.severity or "minor",
        incident_type=data.incident_type or "collision",
        road_type=data.road_type or "local",
        weather_condition=data.weather_condition or "clear",
        time_of_day=data.time_of_day or "afternoon",
        raw_notes=data.raw_notes,
        is_anonymized=True,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)
    return {"id": incident.id, "status": "ingested", "source": data.source}


@router.post("/complaint")
async def submit_complaint(complaint: CitizenComplaint, db: Session = Depends(get_db)):
    """
    Submit a free-text citizen complaint.
    Ollama extracts structured fields; feeds into incidents table.
    """
    extracted = extract_complaint_fields(complaint.complaint_text)

    # Map extracted fields to incident
    time_of_day = extracted.get("time_of_day") or "afternoon"
    severity_map = {"high": "grievous", "medium": "minor", "low": "near_miss"}
    severity = severity_map.get(extracted.get("severity_hint", "medium"), "minor")
    issue_type_map = {
        "speeding": "collision", "lighting": "pedestrian",
        "signage": "collision", "pedestrian": "pedestrian",
        "weather": "collision", "pothole": "collision", "other": "collision"
    }
    incident_type = issue_type_map.get(extracted.get("issue_type", "other"), "collision")

    incident = Incident(
        source="citizen_report",
        location=f"SRID=4326;POINT({complaint.lng or 80.2} {complaint.lat or 13.07})",
        lat=complaint.lat or 13.07,
        lng=complaint.lng or 80.2,
        occurred_at=datetime.now(timezone.utc),
        severity=severity,
        incident_type=incident_type,
        time_of_day=time_of_day,
        raw_notes=complaint.complaint_text[:500],  # Keep anonymized summary
        is_anonymized=True,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    return {
        "id": incident.id,
        "status": "ingested",
        "source": "citizen_report",
        "extracted_fields": extracted,
        "llm_used": extracted.get("_source") == "ollama",
    }


@router.get("/")
async def list_incidents(
    limit: int = 100,
    source: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Incident)
    if source:
        query = query.filter(Incident.source == source)
    incidents = query.order_by(Incident.occurred_at.desc()).limit(limit).all()

    return [
        {
            "id": i.id,
            "source": i.source,
            "lat": float(i.lat or 0),
            "lng": float(i.lng or 0),
            "occurred_at": i.occurred_at.isoformat() if i.occurred_at else None,
            "severity": i.severity,
            "incident_type": i.incident_type,
            "time_of_day": i.time_of_day,
            "weather_condition": i.weather_condition,
        }
        for i in incidents
    ]


@router.get("/stats")
async def incident_stats(db: Session = Depends(get_db)):
    from sqlalchemy import func
    total = db.query(Incident).count()
    by_source = db.query(Incident.source, func.count(Incident.id)).group_by(Incident.source).all()
    by_severity = db.query(Incident.severity, func.count(Incident.id)).group_by(Incident.severity).all()

    return {
        "total": total,
        "by_source": {s: c for s, c in by_source},
        "by_severity": {s: c for s, c in by_severity},
    }
