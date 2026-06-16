#!/usr/bin/env bash
# CyberPulse AI - Start unified application on port 3000
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🛡️  CyberPulse AI Starting..."
echo ""

# Ensure frontend is built
if [ ! -f "frontend/dist/index.html" ]; then
  echo "📦 Building frontend..."
  cd frontend && npm install && npx vite build && cd ..
fi

# Start the Express server
echo "🚀 Starting server on http://0.0.0.0:3000"
echo ""
exec node server.js