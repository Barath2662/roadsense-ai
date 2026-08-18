from fastapi import APIRouter
from app.models import Incident
import uuid

router = APIRouter()

@router.get("/")
def get_incidents():
    incidents = Incident.nodes.all()
    # Serialize neomodel nodes to dict
    data = []
    for inc in incidents:
        data.append({
            "id": inc.uid,
            "source": inc.source,
            "lat": inc.lat,
            "lng": inc.lng,
            "occurred_at": inc.occurred_at.isoformat() if inc.occurred_at else None,
            "severity": inc.severity,
            "incident_type": inc.incident_type,
            "is_anonymized": inc.is_anonymized,
            "road_type": inc.road_type,
            "weather_condition": inc.weather_condition,
            "time_of_day": inc.time_of_day
        })
    return data

@router.post("/")
def create_incident(incident_data: dict):
    # Ensure ID
    if "uid" not in incident_data and "id" not in incident_data:
        incident_data["uid"] = str(uuid.uuid4())
    elif "id" in incident_data:
        incident_data["uid"] = incident_data.pop("id")
        
    new_inc = Incident(**incident_data).save()
    return {"message": "Incident added", "id": new_inc.uid}
