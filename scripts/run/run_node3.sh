#!/usr/bin/env bash
# Start NODE_3 (MongoDB) on port 8003.
# Run from the repository root:
#   bash scripts/run/run_node3.sh
#
# NODE_3 has no PostgreSQL URL — it uses MongoDB for all persistence.

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/apps/backend"

export NODE_ID=NODE_3
export BACKEND_PORT=8003
export BACKEND_HOST=0.0.0.0
# No POSTGRES_URL_NODE_1 / POSTGRES_URL_NODE_2 — NODE_3 does not use PostgreSQL.
export MONGODB_URL="${MONGODB_URL:-mongodb://localhost:27017}"
export MONGODB_DB_NAME="${MONGODB_DB_NAME:-arp_node3}"
export NODE_1_BASE_URL=http://127.0.0.1:8001
export NODE_2_BASE_URL=http://127.0.0.1:8002
export NODE_3_BASE_URL=http://127.0.0.1:8003

echo "Starting NODE_3 on http://0.0.0.0:8003 (MongoDB only) ..."
cd "$BACKEND_DIR" && python -m uvicorn app.main:app --host 0.0.0.0 --port 8003 --reload
