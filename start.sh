#!/bin/bash
# RoadSense AI — Start both servers
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"

echo "🚀 Starting RoadSense AI..."

# Start Neo4j if not running
echo "🔵 Starting Neo4j..."
sudo service neo4j start 2>/dev/null || true

# Start backend
echo "🔵 Starting FastAPI backend (port 8000)..."
cd "$BACKEND_DIR"
source .venv/bin/activate

export NEO4J_URL="bolt://neo4j:roadsense_secret@localhost:7687"
export OLLAMA_URL="http://localhost:11434"
export OPENMETEO_URL="https://api.open-meteo.com/v1"
export OSM_OVERPASS_URL="https://overpass-api.de/api/interpreter"

uvicorn app.main:app --reload --port 8000 &
BACKEND_PID=$!
echo "✅ Backend PID: $BACKEND_PID"

# Start frontend  
echo "⚛️  Starting React frontend (port 5173)..."
cd "$FRONTEND_DIR"
npm run dev &
FRONTEND_PID=$!
echo "✅ Frontend PID: $FRONTEND_PID"

echo ""
echo "🎉 RoadSense AI is running!"
echo "   Frontend: http://localhost:5173"
echo "   Backend API: http://localhost:8000"
echo "   API Docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services"

# Cleanup on exit
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait
