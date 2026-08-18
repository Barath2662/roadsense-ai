# RoadSense AI — Setup & Run Guide

## Quick Start (Local Development, No Docker)

### Prerequisites
- Python 3.11+
- Node.js 20+
- PostgreSQL with PostGIS extension

### 1. Backend Setup

```bash
cd backend

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set environment variables (or create .env)
export DATABASE_URL="postgresql://roadsense:roadsense_secret@localhost:5432/roadsense"
export OLLAMA_URL="http://localhost:11434"

# Start backend (auto-seeds data + trains ML model on first run)
uvicorn app.main:app --reload --port 8000
```

### 2. PostgreSQL + PostGIS Setup

```bash
sudo apt install postgresql postgis
sudo -u postgres psql -c "CREATE USER roadsense WITH PASSWORD 'roadsense_secret';"
sudo -u postgres psql -c "CREATE DATABASE roadsense OWNER roadsense;"
sudo -u postgres psql -d roadsense -c "CREATE EXTENSION IF NOT EXISTS postgis;"
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open: http://localhost:5173

### 4. Ollama LLM (Optional - system works without it)

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.1:8b
ollama serve
```

---

## Docker Compose (Full Stack)

```bash
docker-compose up --build
```

Services:
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Ollama: http://localhost:11434

---

## Architecture

```
Data Sources (Open-Meteo, OSM Overpass, FIR data)
     ↓
Ingestion + Anonymization + Normalization
     ↓
DBSCAN Clustering (scikit-learn, haversine)
     ↓  
Real-time Enrichment (Open-Meteo weather + OSM roads/POI)
     ↓
ML Risk Scoring (GradientBoostingRegressor, trained on cluster features)
     ↓
Rule-based Factor Engine (7 transparent rules, MoRTH-grounded)
     ↓
Intervention Recommender (20+ interventions, cost/impact ranked)
     ↓
Ollama LLM: complaint extraction + coordinator summaries
     ↓
Human-in-the-Loop: Coordinator Approval Dashboard
     ↓
Effectiveness Simulation + Logging
```

## Key Technical Claims (for demo)

- **Real ML**: GradientBoostingRegressor trained from scratch on cluster features, with MAE/R² metrics shown live
- **Real-time data**: Open-Meteo weather + OSM Overpass road/POI data fetched per cluster centroid
- **Transparent AI**: ML score → rule explanation → evidence display. No black box
- **Local LLM**: Ollama llama3.1:8b for complaint extraction and summaries. Fully offline, no API key
- **Zero cost**: Open-Meteo (free, no key), OpenStreetMap (free, open), Ollama (free, local)
