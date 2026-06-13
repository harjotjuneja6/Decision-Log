#!/usr/bin/env bash
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
python -m pip install -r requirements.txt
mkdir -p "$ROOT/frontend/data"
ln -sf "$ROOT/data/conversations.json" "$ROOT/frontend/conversations.json"
ln -sf "$ROOT/data/conversations.json" "$ROOT/frontend/data/conversations.json"
python seed.py
