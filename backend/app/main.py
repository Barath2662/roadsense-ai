"""
FastAPI main application.
Boots the server, creates DB tables, seeds data, trains ML model,
and runs initial clustering on first startup.
"""
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base, SessionLocal
from app.routers import incidents, clusters, interventions, analytics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: create tables → seed data → train ML model → run clustering."""
    logger.info("🚀 RoadSense AI booting up...")

    # Create all tables
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        conn.commit()
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Database tables created")

    db = SessionLocal()
    try:
        # Seed incidents
        from app.data.seed_data import seed_incidents
        count = seed_incidents(db)
        logger.info(f"✅ Incidents seeded: {count} records")

        # Run clustering
        from app.services.clustering import cluster_incidents, build_cluster_features
        cluster_results = cluster_incidents(db)
        logger.info(f"✅ Clustering complete: {len(cluster_results)} clusters found")

        # Build feature matrix and train ML model
        from app.services.risk_scoring import train_from_features
        features = build_cluster_features(db)
        if features:
            train_from_features(features)
            logger.info(f"✅ ML risk model trained on {len(features)} clusters")

        # Enrich clusters + score with ML + run factor engine + generate interventions
        await _analyze_clusters(db)
        logger.info("✅ All clusters analyzed with ML scores, factors, and interventions")

    except Exception as e:
        logger.error(f"Startup error: {e}", exc_info=True)
    finally:
        db.close()

    yield
    logger.info("RoadSense AI shutting down.")


async def _analyze_clusters(db):
    """Enrich, score, and analyze all clusters post-clustering."""
    from app.models import Cluster
    from app.services.enrichment import enrich_cluster
    from app.services.risk_scoring import predict_risk
    from app.services.factor_engine import evaluate_factors, save_factors
    from app.services.intervention_engine import generate_interventions, save_interventions

    clusters = db.query(Cluster).all()
    for cluster in clusters:
        try:
            # Get incidents for this cluster
            incidents_list = [ci.incident for ci in cluster.incidents]
            n = len(incidents_list)
            if n == 0:
                continue

            # Real-time enrichment (Open-Meteo + OSM Overpass)
            enrichment = enrich_cluster(
                float(cluster.centroid_lat),
                float(cluster.centroid_lng),
                radius_m=max(int(cluster.radius_m or 500), 300),
                incidents=incidents_list,
            )
            cluster.enrichment_data = enrichment

            # Build feature vector for ML
            fatal_count = sum(1 for i in incidents_list if i.severity == "fatal")
            grievous_count = sum(1 for i in incidents_list if i.severity == "grievous")
            night_count = sum(1 for i in incidents_list if i.time_of_day == "night")
            rain_count = sum(1 for i in incidents_list if i.weather_condition == "rain")

            features = {
                "incident_count": n,
                "fatal_ratio": fatal_count / n,
                "grievous_ratio": grievous_count / n,
                "minor_ratio": (n - fatal_count - grievous_count) / n,
                "night_incident_ratio": night_count / n,
                "rain_incident_ratio": rain_count / n,
                "has_streetlight": int(enrichment.get("has_streetlight", False)),
                "has_signage": int(enrichment.get("has_signage", False)),
                "road_type_encoded": {"highway": 2, "arterial": 1, "local": 0}.get(
                    enrichment.get("road_type", "local"), 0
                ),
                "avg_speed_estimate": enrichment.get("avg_speed_estimate", 65),
                "speed_limit": enrichment.get("speed_limit", 50),
                "nearby_school_distance_m": enrichment.get("nearby_school_distance_m", 500),
                "nearby_hospital_distance_m": enrichment.get("nearby_hospital_distance_m", 1000),
                "recurrence_weeks": cluster.time_pattern.get("recurrence_weeks", 10) if cluster.time_pattern else 10,
                **enrichment,
            }

            # ML risk score
            ml_score = predict_risk(features)
            cluster.ml_risk_score = ml_score

            # Update severity score
            sev_weights = {"fatal": 5, "grievous": 2, "minor": 1, "near_miss": 0.5}
            cluster.severity_score = sum(sev_weights.get(i.severity, 1) for i in incidents_list)

            db.flush()

            # Factor engine
            factors = evaluate_factors({**features, **enrichment})
            save_factors(db, cluster.id, factors)

            # Intervention engine
            interventions = generate_interventions(factors, float(cluster.severity_score), cluster.id)
            save_interventions(db, cluster.id, interventions)

            # Update status
            cluster.status = "analyzed"
            db.flush()

        except Exception as e:
            logger.warning(f"Cluster {cluster.id} analysis error: {e}")

    db.commit()


app = FastAPI(
    title="RoadSense AI API",
    description="Road safety analysis platform: clustering, ML risk scoring, factor explainability, intervention recommendations",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(incidents.router, prefix="/api/incidents", tags=["Incidents"])
app.include_router(clusters.router, prefix="/api/clusters", tags=["Clusters"])
app.include_router(interventions.router, prefix="/api/interventions", tags=["Interventions"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "RoadSense AI",
        "version": "2.0.0",
    }


@app.get("/api/status")
async def api_status():
    """System status including LLM and DB connectivity."""
    from app.services.llm_service import check_ollama_status
    from app.database import engine
    db_ok = False
    try:
        with engine.connect() as conn:
            from sqlalchemy import text
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        pass

    ollama = check_ollama_status()
    return {
        "database": "connected" if db_ok else "error",
        "ollama": ollama,
        "ml_model": "loaded",
    }
