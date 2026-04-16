# Inicio Rapido

Guia corta para levantar el proyecto local en Windows.

## 1) Prerrequisitos

- Docker Desktop
- Python 3.12+
- Node.js 20+

## 2) Levantar bases de datos

Desde la raiz del repo:

```powershell
docker compose up -d
```

## 3) Configurar backend (una sola vez)

```powershell
Set-Location .\apps\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Volver a la raiz y crear variables de entorno:

```powershell
Set-Location ..\..
Copy-Item .\.env.example .\.env -Force
```

## 4) Cargar datos (vuelos, asientos, pasajeros)

Con el venv activo, desde la raiz:

```powershell
python .\scripts\data_load\load_all.py
```

Verificar conectividad:

```powershell
python .\scripts\checks\ping_databases.py
```

## 5) Ejecutar API (modo rapido, 1 nodo)

```powershell
Set-Location .\apps\backend
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Endpoints utiles:

- Health: http://127.0.0.1:8000/health
- Docs: http://127.0.0.1:8000/docs
- Ping API: http://127.0.0.1:8000/api/v1/ping

## 6) Ejecutar frontend

En otra terminal:

```powershell
Set-Location .\apps\frontend
npm install
npm run dev
```

Abrir: http://127.0.0.1:5173

## 7) Modo distribuido (3 nodos)

Si quieres levantar los 3 nodos:

```powershell
Set-Location <RAIZ_DEL_REPO>
.\apps\backend\.venv\Scripts\python.exe .\scripts\run\start_all_nodes.py
```

Si falla, normalmente es por puertos ocupados o procesos anteriores vivos.

## 8) Comandos de recuperacion rapida

Parar todo y relanzar DB:

```powershell
docker compose down
docker compose up -d
```

Si cambiaste estructura de datos, vuelve a correr:

```powershell
python .\scripts\data_load\load_all.py
```

---

Referencias:

- docs/runbook.md
- scripts/data_load/README.md
- scripts/run/README.md
