"""
Start all three ARP distributed nodes as separate subprocess in the background.

Usage (from repository root):
    python scripts/run/start_all_nodes.py

Each node runs on its own port:
    NODE_1  →  http://127.0.0.1:8001   (PostgreSQL)
    NODE_2  →  http://127.0.0.1:8002   (PostgreSQL)
    NODE_3  →  http://127.0.0.1:8003   (MongoDB)

Press Ctrl-C to stop all three nodes.

Environment overrides:
    POSTGRES_URL_NODE_1, POSTGRES_URL_NODE_2, MONGODB_URL, MONGODB_DB_NAME
    NODE_1_BASE_URL, NODE_2_BASE_URL, NODE_3_BASE_URL
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "apps" / "backend"

# DB defaults (same as .env and docker-compose.yml)
DEFAULTS = {
    "POSTGRES_URL_NODE_1": "postgresql+psycopg://arp:arp_dev_secret@localhost:55432/arp_node1",
    "POSTGRES_URL_NODE_2": "postgresql+psycopg://arp:arp_dev_secret@localhost:55433/arp_node2",
    "MONGODB_URL": "mongodb://localhost:27017",
    "MONGODB_DB_NAME": "arp_node3",
    "NODE_1_BASE_URL": "http://127.0.0.1:8001",
    "NODE_2_BASE_URL": "http://127.0.0.1:8002",
    "NODE_3_BASE_URL": "http://127.0.0.1:8003",
    "DISTRIBUTED_TIMEOUT_SECONDS": "30",
}

NODE_CONFIGS = [
    {
        "NODE_ID": "NODE_1",
        "BACKEND_PORT": "8001",
    },
    {
        "NODE_ID": "NODE_2",
        "BACKEND_PORT": "8002",
    },
    {
        "NODE_ID": "NODE_3",
        "BACKEND_PORT": "8003",
        # NODE_3 does not use PostgreSQL — omit PG URLs so settings.py returns None
        "POSTGRES_URL_NODE_1": "",
        "POSTGRES_URL_NODE_2": "",
    },
]


def _node_env(node_config: dict) -> dict[str, str]:
    env = {**os.environ}
    # Apply global defaults first
    for key, val in DEFAULTS.items():
        env.setdefault(key, val)
    # Apply node-specific overrides
    for key, val in node_config.items():
        env[key] = val
    return env


def main() -> None:
    processes: list[subprocess.Popen] = []
    shutdown_event = False

    def signal_handler(signum, frame):
        nonlocal shutdown_event
        shutdown_event = True

    # Register signal handler for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)

    try:
        for cfg in NODE_CONFIGS:
            node_id = cfg["NODE_ID"]
            port = cfg["BACKEND_PORT"]
            env = _node_env(cfg)

            cmd = [
                sys.executable, "-m", "uvicorn",
                "app.main:app",
                "--host", "0.0.0.0",
                "--port", port,
                "--reload",
            ]

            print(f"Starting {node_id} on port {port} ...")
            proc = subprocess.Popen(
                cmd,
                cwd=str(BACKEND_DIR),
                env=env,
            )
            processes.append(proc)
            time.sleep(1)  # stagger starts to avoid port-binding races

        print("\nAll 3 nodes started.  Press Ctrl-C to stop.\n")
        print("  NODE_1 → http://127.0.0.1:8001/health")
        print("  NODE_2 → http://127.0.0.1:8002/health")
        print("  NODE_3 → http://127.0.0.1:8003/health")
        print()

        # Monitor processes until shutdown signal
        while not shutdown_event:
            # Check if any process has died unexpectedly
            for i, proc in enumerate(processes):
                if proc.poll() is not None:
                    cfg = NODE_CONFIGS[i]
                    print(f"\nWARNING: {cfg['NODE_ID']} (PID {proc.pid}) has exited with code {proc.returncode}")
                    
            time.sleep(0.5)

    except KeyboardInterrupt:
        print("\nShutting down all nodes ...")
        shutdown_event = True
        for proc in processes:
            try:
                if sys.platform == "win32":
                    # Windows: use CTRL_C_EVENT
                    proc.send_signal(signal.CTRL_C_EVENT)
                else:
                    # Unix: use SIGTERM
                    proc.send_signal(signal.SIGTERM)
            except Exception as e:
                print(f"Error sending signal to process {proc.pid}: {e}")
            
        # Wait for graceful shutdown
        time.sleep(2)
        for proc in processes:
            try:
                if proc.poll() is None:  # Still running
                    proc.kill()
            except Exception:
                pass
        print("All nodes stopped.")
    except Exception as e:
        print(f"Unexpected error: {e}")
        for proc in processes:
            try:
                proc.kill()
            except Exception:
                pass


if __name__ == "__main__":
    main()
