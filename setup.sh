#!/bin/bash
# RoadSense AI — One-click setup script (No Docker required)
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"

echo "🚀 RoadSense AI Setup"
echo "========================="

# ── Neo4j ──────────────────────────────────────────────────────────────
echo ""
echo "📦 Checking Neo4j..."
if ! command -v docker &>/dev/null; then
  echo "Docker is required for Neo4j. Please install Docker."
  exit 1
fi

# Start Neo4j via Docker
echo "Starting Neo4j in Docker..."
docker run -d --name roadsense_neo4j -p 7474:7474 -p 7687:7687 \
  --env NEO4J_AUTH=neo4j/roadsense_secret neo4j:5 || echo "Neo4j container may already be running"

echo "✅ Neo4j ready"

# ── Python venv ──────────────────────────────────────────────────────────────
echo ""
echo "🐍 Setting up Python virtual environment..."
cd "$BACKEND_DIR"

if ! python3 -m venv --help &>/dev/null; then
  sudo apt-get install -y python3-venv python3-pip
fi

python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q
echo "✅ Python dependencies installed"

# ── Frontend ─────────────────────────────────────────────────────────────────
echo ""
echo "⚛️  Setting up frontend..."
cd "$FRONTEND_DIR"
npm install -q
echo "✅ Frontend dependencies installed"

echo ""
echo "🎉 Setup complete!"
echo ""
echo "To run:"
echo "  Backend:  cd backend && source .venv/bin/activate && uvicorn app.main:app --reload"
echo "  Frontend: cd frontend && npm run dev"
echo ""
echo "  Or use: ./start.sh"
