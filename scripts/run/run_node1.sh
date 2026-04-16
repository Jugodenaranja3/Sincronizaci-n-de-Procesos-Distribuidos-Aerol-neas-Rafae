#!/usr/bin/env bash
# Start NODE_1 (PostgreSQL) on port 8001.
# Run from the repository root:
#   bash scripts/run/run_node1.sh
#
# Expects the databases to be reachable (docker compose up -d recommended first).
# Override DB URLs with environment variables if needed.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/apps/backend"

export NODE_ID=NODE_1
export BACKEND_PORT=8001
export BACKEND_HOST=0.0.0.0
export POSTGRES_URL_NODE_1="${POSTGRES_URL_NODE_1:-postgresql+psycopg://arp:arp_dev_secret@localhost:55432/arp_node1}"
export POSTGRES_URL_NODE_2="${POSTGRES_URL_NODE_2:-postgresql+psycopg://arp:arp_dev_secret@localhost:55433/arp_node2}"
export MONGODB_URL="${MONGODB_URL:-mongodb://localhost:27017}"
export MONGODB_DB_NAME="${MONGODB_DB_NAME:-arp_node3}"
# Peer node base URLs (used by the internal HTTP client)
export NODE_1_BASE_URL=http://127.0.0.1:8001
export NODE_2_BASE_URL=http://127.0.0.1:8002
export NODE_3_BASE_URL=http://127.0.0.1:8003

echo "Starting NODE_1 on http://0.0.0.0:8001 ..."
cd "$BACKEND_DIR" && python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
