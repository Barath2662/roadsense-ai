import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from neomodel import config

from app.database import init_db
from app.data.seed_data import ensure_seed_data
from app.services.clustering import run_clustering
from app.services.risk_scoring import train_risk_model
from app.routers import incidents, clusters, analytics, interventions

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize Neomodel DB Connection
    print("Connecting to Neo4j...")
    init_db()
    
    # Run Bootstrapping Data Pipeline
    print("Bootstrapping Database & ML Pipeline...")
    ensure_seed_data()
    train_risk_model()
    run_clustering()
    
    print("Application Startup Complete")
    yield
    print("Application Shutdown")

app = FastAPI(title="RoadSense AI Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(incidents.router, prefix="/api/incidents", tags=["incidents"])
app.include_router(clusters.router, prefix="/api/clusters", tags=["clusters"])
app.include_router(interventions.router, prefix="/api/interventions", tags=["interventions"])
app.include_router(analytics.router, prefix="/api/analytics", tags=["analytics"])

@app.get("/")
def root():
    return {"status": "ok", "message": "RoadSense AI API (Neo4j Backend) running"}
