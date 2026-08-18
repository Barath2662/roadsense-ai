"""
DBSCAN clustering service.
Groups incidents into blackspot clusters using haversine distance.
Adds temporal recurrence scoring (how many distinct weeks show activity).
"""
import numpy as np
from sklearn.cluster import DBSCAN
from datetime import timezone
from collections import defaultdict
from sqlalchemy.orm import Session
from app.models import Incident, Cluster, ClusterIncident


SEVERITY_WEIGHTS = {"fatal": 5, "grievous": 2, "minor": 1, "near_miss": 0.5}


def cluster_incidents(
    db: Session,
    eps_km: float = 0.4,
    min_samples: int = 3,
) -> list[dict]:
    """
    Run DBSCAN on all incidents. Returns list of cluster dicts.
    Stores clusters and cluster_incident links in DB.
    """
    incidents = db.query(Incident).all()
    if not incidents:
        return []

    coords = np.array([[float(i.lat), float(i.lng)] for i in incidents])
    kms_per_radian = 6371.0088
    eps = eps_km / kms_per_radian

    coords_rad = np.radians(coords)
    db_model = DBSCAN(eps=eps, min_samples=min_samples, metric="haversine")
    labels = db_model.fit_predict(coords_rad)

    # Group by cluster label
    cluster_groups: dict[int, list] = defaultdict(list)
    for incident, label in zip(incidents, labels):
        if label != -1:  # -1 = noise
            cluster_groups[label].append(incident)

    # Clear existing clusters
    db.query(ClusterIncident).delete()
    db.query(Cluster).delete()
    db.commit()

    result_clusters = []

    for label, group in cluster_groups.items():
        lats = [float(i.lat) for i in group]
        lngs = [float(i.lng) for i in group]
        centroid_lat = np.mean(lats)
        centroid_lng = np.mean(lngs)

        # Radius: max haversine distance from centroid to any incident (meters)
        radius_m = _compute_radius_m(centroid_lat, centroid_lng, lats, lngs)

        # Severity score
        severity_score = sum(SEVERITY_WEIGHTS.get(i.severity, 1) for i in group)

        # Time pattern
        time_pattern = _compute_time_pattern(group)

        # Recurrence weeks
        recurrence_weeks = _compute_recurrence_weeks(group)

        # Determine location name from nearest incident notes
        location_name = _infer_location_name(group)

        cluster = Cluster(
            centroid=f"SRID=4326;POINT({centroid_lng} {centroid_lat})",
            centroid_lat=centroid_lat,
            centroid_lng=centroid_lng,
            radius_m=radius_m,
            incident_count=len(group),
            severity_score=round(severity_score, 2),
            time_pattern=time_pattern,
            status="detected",
            location_name=location_name,
        )
        db.add(cluster)
        db.flush()

        for incident in group:
            link = ClusterIncident(cluster_id=cluster.id, incident_id=incident.id)
            db.add(link)

        result_clusters.append({
            "id": cluster.id,
            "centroid_lat": centroid_lat,
            "centroid_lng": centroid_lng,
            "radius_m": radius_m,
            "incident_count": len(group),
            "severity_score": severity_score,
            "time_pattern": time_pattern,
            "location_name": location_name,
        })

    db.commit()
    return result_clusters


def _compute_radius_m(clat: float, clng: float, lats: list, lngs: list) -> int:
    """Max Haversine distance from centroid to any point in meters."""
    R = 6371000  # meters
    max_dist = 0
    for lat, lng in zip(lats, lngs):
        dlat = np.radians(lat - clat)
        dlng = np.radians(lng - clng)
        a = np.sin(dlat / 2) ** 2 + np.cos(np.radians(clat)) * np.cos(np.radians(lat)) * np.sin(dlng / 2) ** 2
        dist = 2 * R * np.arcsin(np.sqrt(a))
        if dist > max_dist:
            max_dist = dist
    return int(max_dist)


def _compute_time_pattern(group: list) -> dict:
    """Extract peak hours and days from incident group."""
    hour_counts: dict[int, int] = defaultdict(int)
    day_counts: dict[str, int] = defaultdict(int)
    days_map = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    for i in group:
        if i.occurred_at:
            dt = i.occurred_at
            hour_counts[dt.hour] += 1
            day_counts[days_map[dt.weekday()]] += 1

    sorted_hours = sorted(hour_counts, key=hour_counts.get, reverse=True)[:3]
    sorted_days = sorted(day_counts, key=day_counts.get, reverse=True)[:3]

    return {
        "peak_hours": sorted_hours,
        "peak_days": sorted_days,
        "hour_distribution": dict(hour_counts),
    }


def _compute_recurrence_weeks(group: list) -> int:
    """How many distinct ISO weeks had incidents."""
    weeks = set()
    for i in group:
        if i.occurred_at:
            iso_week = i.occurred_at.isocalendar()[:2]  # (year, week)
            weeks.add(iso_week)
    return len(weeks)


def build_cluster_features(db: Session) -> list[dict]:
    """Build feature vectors for ML training from clustered incidents."""
    clusters = db.query(Cluster).all()
    feature_rows = []

    for cluster in clusters:
        incidents = [ci.incident for ci in cluster.incidents]
        if not incidents:
            continue

        n = len(incidents)
        fatal_count = sum(1 for i in incidents if i.severity == "fatal")
        grievous_count = sum(1 for i in incidents if i.severity == "grievous")
        minor_count = sum(1 for i in incidents if i.severity == "minor")
        night_count = sum(1 for i in incidents if i.time_of_day == "night")
        rain_count = sum(1 for i in incidents if i.weather_condition == "rain")

        # Road type encoding
        road_types = [i.road_type for i in incidents if i.road_type]
        road_type_mode = max(set(road_types), key=road_types.count) if road_types else "local"
        road_type_encoded = {"highway": 2, "arterial": 1, "local": 0}.get(road_type_mode, 0)

        recurrence_weeks = _compute_recurrence_weeks(incidents)

        # Risk score target: weighted formula
        risk_score = min(100, (fatal_count * 5 + grievous_count * 2 + minor_count * 1) * 10 / max(n, 1) * 5)

        feature_rows.append({
            "cluster_id": cluster.id,
            "incident_count": n,
            "fatal_ratio": fatal_count / n,
            "grievous_ratio": grievous_count / n,
            "minor_ratio": minor_count / n,
            "night_incident_ratio": night_count / n,
            "rain_incident_ratio": rain_count / n,
            "has_streetlight": 0,     # enriched post-hoc
            "has_signage": 0,
            "road_type_encoded": road_type_encoded,
            "avg_speed_estimate": 70,  # enriched post-hoc
            "speed_limit": 50,
            "nearby_school_distance_m": 300,
            "nearby_hospital_distance_m": 600,
            "recurrence_weeks": recurrence_weeks,
            "risk_score": round(risk_score, 2),
        })

    return feature_rows


def _infer_location_name(group: list) -> str:
    """Infer location name from incident notes."""
    for i in group:
        if i.raw_notes and "near" in i.raw_notes:
            try:
                return i.raw_notes.split("near ")[1].split(".")[0].strip()
            except Exception:
                pass
    return "Unknown Location"
