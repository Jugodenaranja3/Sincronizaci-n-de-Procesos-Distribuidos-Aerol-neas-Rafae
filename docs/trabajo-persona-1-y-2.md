# Trabajo Persona 1 y Persona 2 — Backend (Fase 1)

Documento de alcance para quienes asumen **Persona 1** (datos e integración) y **Persona 2** (negocio, rutas, PDF y APIs públicas). Complementa la especificación oficial del proyecto (`documentacion.md`); ante cualquier contradicción, prevalece ese documento.

**Infraestructura de bases de datos:** según la guía oficial, **local con Docker Compose**: PostgreSQL 16 (dos instancias, NODE_1 y NODE_2) y MongoDB 7 (NODE_3). Se asume **Docker Desktop** disponible en los equipos de desarrollo.

**Este archivo** resume alcance y responsabilidades P1+P2. **El detalle de qué hay en cada carpeta** del código está en los `README.md` locales (lista abajo), para no duplicar nombres de archivos aquí.

### README por carpeta (contexto técnico)

| Ruta | Contenido |
|------|-----------|
| `apps/backend/app/backend_data/README.md` | Persistencia, carga CSV, normalización, validación, asientos. |
| `apps/backend/app/backend_business/README.md` | Negocio y API pública (Persona 2). |
| `apps/frontend/README.md` | Shell Vite/React. |
| `scripts/data_load/README.md` | `load_postgres.py` / `load_mongo.py`. |
| `data/README.md` | Dataset de vuelos oficial y matrices opcionales. |
| `data/input/README.md` | Formato de matrices opcionales. |
| `apps/backend/app/sync_logic/README.md` | Reservado (fuera de alcance P1+P2). |
| `apps/backend/app/sync_runtime/README.md` | Reservado (fuera de alcance P1+P2). |

---

## Persona 1 — Backend datos, configuración e integración base

### Misión

Dejar el núcleo técnico que sostiene el proyecto: configuración central, persistencia, dataset, matrices, scripts de carga, normalización, estructura ejecutable y archivos compartidos que el resto del equipo debe usar.

### Carpetas y archivos bajo responsabilidad de Persona 1

| Área | Rutas |
|------|--------|
| Datos y persistencia base | `apps/backend/app/backend_data/` |
| Configuración | `config/`, `config/env/`, `config/configurables.example.env`, `.env.example` |
| Datos de entrada | `data/` |
| Definición / scripts DB | `db/` |
| Scripts | `scripts/data_load/`, `scripts/run/`, `scripts/checks/` |
| Contenedores | `docker-compose.yml` |
| Punto de entrada backend | `apps/backend/app/main.py`, `apps/backend/app/settings.py` |
| Frontend base compartido | `apps/frontend/src/main.jsx`, `router.jsx`, `shared/` |
| Documentación mínima del proyecto | `README.md`, `docs/configurables.md`, `docs/runbook.md`, `docs/data-model/entity-map.md`, `docs/integration-map.md` |

### Tareas (resumen operativo)

1. **Configuración central:** `config/app_settings.py` y entorno con todos los configurables oficiales (incl. refund delay, porcentajes iniciales, timeout distribuido, criterios de ruta).
2. **Infra local:** Docker Compose con **PostgreSQL** (dos servicios para simular NODE_1 y NODE_2) y **MongoDB 7** para NODE_3; base preparada para **tres procesos backend** y un frontend en la misma máquina (puertos y `NODE_ID` distintos vía configuración).
3. **Persistencia en `backend_data`:** conexiones PostgreSQL y MongoDB, sesiones/clientes, repositorios base y modelos alineados al modelo de datos oficial.
4. **Carga de datos:** script sobre el CSV oficial `data/02 - Practica 3 Dataset Flights.csv`; matrices en `data/input/` opcionales (ver `data/README.md`).
5. **Normalización:** todos los vuelos futuros en estado `SCHEDULED` antes de operar.
6. **Validación de coherencia:** reglas operativas (p. ej. aeronave no iniciando rutas desde aeropuertos imposibles, según especificación).
7. **Integración:** `backend_data` consumible por `backend_business` y `sync_runtime` **sin duplicar** la capa de persistencia.
8. **Consolidación:** única persona autorizada a cambiar de forma coordinada `main.py`, `settings.py`, `main.jsx`, `router.jsx` y `shared/`.

### Persona 1 no implementa

- Lógica de negocio completa (reservas, compras, etc.) en el sentido funcional final.
- Lamport, relojes vectoriales ni resolución de conflictos distribuidos.
- Endpoints públicos completos ni endpoints internos de sincronización.

### Criterio de “terminado” (Persona 1)

- Bases levantan con Compose; conexiones verificadas.
- Dataset y matrices cargan correctamente.
- Vuelos futuros normalizados; validación de aeronaves presente.
- Configurables centralizados y documentados.
- `backend_data` listo para consumo por Persona 2 y módulos de sync (P3/P4).

---

## Persona 2 — Backend negocio, rutas, PDF y APIs públicas

### Misión

Construir el backend **funcional y visible**: reglas de negocio, búsqueda, reserva, compra, cancelación, refund, rutas óptimas, soporte a dashboard en backend, generación de PDF y **todos los endpoints públicos** definidos en el contrato oficial.

### Carpetas y archivos bajo responsabilidad de Persona 2

| Área | Rutas |
|------|--------|
| Negocio | `apps/backend/app/backend_business/` |
| Índice de API | `docs/api-index.md` |

### Tareas (resumen operativo)

1. **Servicios de negocio:** búsqueda y detalle de vuelos, mapa de asientos, pasajeros (búsqueda por pasaporte, alta, listado por vuelo), reserva, compra, cancelación, solicitud y confirmación de refund, resúmenes de dashboard (summary y flights).
2. **Rutas óptimas:** Dijkstra y TSP (o aproximación razonable), con criterio principal `LOWEST_COST` y secundario `LOWEST_TIME`, exponiendo ambas variantes cuando corresponda.
3. **Reglas sensibles:** no reservar asiento no disponible; no comprar vendido; no comprar reservado por otro; no reutilizar asiento en `REFUND_PENDING`; ticket solo con compra válida.
4. **Contratos públicos:** implementación alineada al Documento 5 (especificación de API).
5. **Respuesta estándar JSON:** `success`, `message`, `data`, `meta` (incl. relojes cuando aplique en contrato), `errors`.
6. **PDF:** boletos solo para tickets en estado `PAID` (ReportLab).
7. **Extensión futura:** dejar el diseño preparado para una posible extensión tipo Wallet **sin** retrasar lo obligatorio.
8. **Pruebas de negocio** sobre los flujos listados en la guía oficial.
9. **Documentación:** documento externo propio del módulo (si el curso lo exige) y actualización de `docs/api-index.md`.

### Persona 2 no implementa

- Reimplementar la persistencia base (usa lo que expone Persona 1).
- Lamport/vector clocks como lógica nueva de sync.
- Replicación entre nodos ni endpoints internos (`/internal/v1/...`).

### Criterio de “terminado” (Persona 2)

- Endpoints públicos responden según contrato.
- Reglas de negocio y rutas cumplen la especificación.
- Dashboard backend y generación/descarga de PDF operativos.

---

## Cómo encajan Persona 1 y Persona 2

```text
Persona 1 ──► backend_data + Compose + config + scripts + frontend base
                    │
                    ▼
Persona 2 ──► backend_business (usa repositorios/sesiones de P1)
```

Persona 2 no debe reimplementar persistencia ni colocar aquí lógica de sincronización distribuida (eso corresponde a otros integrantes del repo, fuera de este alcance).

---

## Documentación adicional recomendada

Además de este archivo, la guía oficial pide **documentación externa por persona** (p. ej. `DOC-P1-backend-data` y `DOC-P2-backend-business` en `.docx` o `.txt`) con: qué se hizo, archivos tocados, dependencias, configurables que afectan el módulo y cómo probar. Este `.md` sirve como **resumen de equipo**; los documentos por persona pueden detallar implementación concreta.

---

## Referencia

- Especificación y tareas detalladas: `documentacion.md` (secciones de stack, modelo de datos, reparto Fase 1, ejecución por persona y guía de verificación).
