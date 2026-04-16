# Frontend (React 18 + Vite)

Base compartida consolidada por Persona 1: entrada (`src/main.jsx`), rutas (`src/router.jsx`) y utilidades comunes (`src/shared/`).

- **Persona 1:** mantiene la estructura mínima y el proxy hacia el backend en `vite.config.js`.
- **Persona 2 (fase posterior):** expone estado/API para flujos de venta según el documento oficial.
- **Fase 2 del proyecto:** dashboard y UX de ventas según reparto del `documentacion.md`.

## Instrucciones de arranque

1. Abre una terminal en `apps/frontend`.
2. Instala dependencias:
   ```bash
   npm install
   ```
3. Inicia el servidor de desarrollo:
   ```bash
   npm run dev
   ```
4. Abre el navegador en `http://localhost:5173`.

> El frontend está configurado para trabajar con el backend a través del proxy definido en `vite.config.js`.

### Requisitos previos

- Node.js instalado (versión recomendada >= 18)
- Python 3.12+ para el backend
- Backend levantado y accesible en el puerto configurado en `apps/backend` (por defecto `8000` o `8001` según nodo)

## Backend y nodos

El backend se ejecuta desde `apps/backend`. Para arrancar los nodos distribuidos sigue estos pasos:

1. Crea y activa el entorno virtual en `apps/backend`:
   ```bash
   cd apps/backend
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Levanta las bases de datos de desarrollo usando Docker desde la raíz del repositorio:
   ```bash
   docker compose up -d
   ```
3. Carga los datos necesarios en la base de datos:
   ```bash
   cd ..\..
   python scripts/data_load/load_all.py
   ```
4. Inicia los 3 nodos backend desde la raíz del repositorio:
   ```bash
   python scripts/run/start_all_nodes.py
   ```

Por defecto los nodos quedan disponibles en:

- `NODE_1` → `http://127.0.0.1:8001`
- `NODE_2` → `http://127.0.0.1:8002`
- `NODE_3` → `http://127.0.0.1:8003`

> El frontend usa el proxy de `vite.config.js` para conectar con `NODE_1`.

### Modo simple alternativo

Si solo quieres correr un backend local sin la topología de 3 nodos, puedes arrancar una sola instancia FastAPI:

```bash
cd apps/backend
.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

En este caso, haz que el frontend apunte a `http://127.0.0.1:8000` si no usas el proxy de `NODE_1`.
