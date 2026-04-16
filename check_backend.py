#!/usr/bin/env python3
"""Verifica el estado del backend y bases de datos."""

import subprocess
import sys
import requests
import time

def check_docker_containers():
    """Verifica si los contenedores Docker están activos."""
    try:
        result = subprocess.run(
            ["docker", "ps", "--format", "table {{.Names}}\t{{.Status}}"],
            capture_output=True,
            text=True,
            timeout=5
        )
        print("=== Docker Containers ===")
        print(result.stdout)
        return result.returncode == 0
    except Exception as e:
        print(f"Error checking Docker: {e}")
        return False

def start_docker_compose():
    """Inicia los servicios Docker."""
    try:
        print("\n=== Starting Docker Compose ===")
        result = subprocess.run(
            ["docker-compose", "up", "-d"],
            cwd=r"c:\Distribuidos\Aerolinea\Sincronizaci-n-de-Procesos-Distribuidos-Aerol-neas-Rafae",
            capture_output=True,
            text=True,
            timeout=60
        )
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        return result.returncode == 0
    except Exception as e:
        print(f"Error starting Docker Compose: {e}")
        return False

def check_health():
    """Verifica el endpoint /health del backend."""
    try:
        response = requests.get("http://127.0.0.1:8000/health", timeout=5)
        print("\n=== Backend Health Check ===")
        print(response.json())
        return response.status_code == 200
    except requests.exceptions.ConnectionError:
        print("\n❌ Backend no está corriendo en http://127.0.0.1:8000")
        return False
    except Exception as e:
        print(f"Error checking health: {e}")
        return False

if __name__ == "__main__":
    print("Verificando estado del sistema...\n")
    
    # Verificar Docker
    docker_ok = check_docker_containers()
    
    if not docker_ok:
        print("\n⚠️  Docker containers no están activos. Iniciando...")
        start_docker_compose()
        print("⏳ Esperando a que los servicios se inicien...")
        time.sleep(5)
    
    # Verificar Backend
    health_ok = check_health()
    
    if not health_ok:
        print("\n❌ Backend no está respondiendo. Próximo paso: iniciar el backend")
        print("   cd apps/backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000")
    else:
        print("\n✅ Todo está funcionando correctamente")
