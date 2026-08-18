#!/bin/bash
# RoadSense AI — One-click setup script (No Docker required)
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"

echo "🚀 RoadSense AI Setup"
echo "========================="

# ── PostgreSQL ──────────────────────────────────────────────────────────────
echo ""
echo "📦 Setting up PostgreSQL + PostGIS..."
if ! command -v psql &>/dev/null; then
  sudo apt-get install -y postgresql postgis postgresql-contrib
fi

# Start PostgreSQL
sudo service postgresql start 2>/dev/null || true

# Create DB and user
sudo -u postgres psql 2>/dev/null <<'PSQL' || true
CREATE USER roadsense WITH PASSWORD 'roadsense_secret';
CREATE DATABASE roadsense OWNER roadsense;
GRANT ALL PRIVILEGES ON DATABASE roadsense TO roadsense;
PSQL

sudo -u postgres psql -d roadsense <<'PSQL' || true
CREATE EXTENSION IF NOT EXISTS postgis;
PSQL

echo "✅ PostgreSQL ready"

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
