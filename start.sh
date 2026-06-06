#!/usr/bin/env bash
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"

echo "──────────────────────────────────────"
echo "  DecisionLog — starting up"
echo "──────────────────────────────────────"

# Check .env
if [ ! -f "$BACKEND/.env" ]; then
  echo ""
  echo "⚠️  No .env found. Copying .env.example → backend/.env"
  cp "$ROOT/.env.example" "$BACKEND/.env"
  echo "   Edit backend/.env and add your API key before using AI features."
fi

# Install Python deps
echo ""
echo "→ Installing Python dependencies…"
cd "$BACKEND"
python3 -m pip install -r requirements.txt -q

# Seed the database
echo ""
echo "→ Seeding database with sample decisions…"
python3 seed.py

# Start backend
echo ""
echo "→ Starting backend on http://localhost:8000"
python3 -m uvicorn main:app --reload --port 8000 &
BACKEND_PID=$!

# Link sample conversations into frontend (python http.server blocks ../ paths)
mkdir -p "$FRONTEND/data"
ln -sf "$ROOT/data/conversations.json" "$FRONTEND/conversations.json"
ln -sf "$ROOT/data/conversations.json" "$FRONTEND/data/conversations.json"

# Start frontend
echo ""
echo "→ Starting frontend on http://localhost:3000"
cd "$FRONTEND"
python3 -m http.server 3000 &
FRONTEND_PID=$!

echo ""
echo "──────────────────────────────────────"
echo "  App:     http://localhost:3000"
echo "  API:     http://localhost:8000"
echo "  API docs: http://localhost:8000/docs"
echo "──────────────────────────────────────"
echo ""
echo "Press Ctrl+C to stop both servers."

# Wait and clean up on exit
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Stopped.'" EXIT
wait
