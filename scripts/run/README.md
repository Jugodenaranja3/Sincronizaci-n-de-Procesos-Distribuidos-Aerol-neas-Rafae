# Scripts de ejecución

Comandos concretos están en `docs/runbook.md` (raíz del repositorio).

Resumen:

- Backend: desde `apps/backend`, con entorno virtual y dependencias instaladas:  
  `python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`
- Frontend: desde `apps/frontend`: `npm install` y `npm run dev`

Para tres nodos en la misma máquina, repetir el backend con `NODE_ID`, `POSTGRES_URL` o solo Mongo, y `BACKEND_PORT` distintos (p. ej. 8000, 8001, 8002).
