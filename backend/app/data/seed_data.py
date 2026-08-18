import random
from datetime import datetime, timedelta, timezone
from app.models import Incident, Cluster

def generate_random_incidents(num=150):
    # Base coordinates for Chennai
    base_lat = 13.0827
    base_lng = 80.2707

    sources = ["police_fir", "citizen_report", "field_inspection"]
    severities = ["fatal", "grievous", "minor", "near_miss"]
    types = ["collision", "pedestrian", "two_wheeler", "hit_and_run"]
    weather = ["clear", "rain", "fog", "heavy_rain"]
    road_types = ["highway", "arterial", "local", "intersection"]

    now = datetime.now(timezone.utc)

    for _ in range(num):
        lat = base_lat + random.uniform(-0.1, 0.1)
        lng = base_lng + random.uniform(-0.1, 0.1)
        occurred_at = now - timedelta(days=random.randint(0, 365))
        hour = occurred_at.hour
        if 6 <= hour < 12:
            time_of_day = "morning"
        elif 12 <= hour < 17:
            time_of_day = "afternoon"
        elif 17 <= hour < 21:
            time_of_day = "evening"
        else:
            time_of_day = "night"

        Incident(
            source=random.choice(sources),
            lat=lat,
            lng=lng,
            occurred_at=occurred_at,
            severity=random.choice(severities),
            incident_type=random.choice(types),
            raw_notes="Generated sample incident record.",
            is_anonymized=True,
            road_type=random.choice(road_types),
            weather_condition=random.choice(weather),
            time_of_day=time_of_day
        ).save()


def ensure_seed_data():
    try:
        if len(Incident.nodes.all()) == 0:
            print("No incidents found in Neo4j. Seeding random data...")
            generate_random_incidents()
            print("✅ 150 Sample Incidents Seeded.")
    except Exception as e:
        print(f"Error seeding data: {e}")
