# Rutas Actuales y Flujo de Compra Real

## Como se consumen las rutas en el sistema

La matriz no se consume directo desde frontend como CSV.

Flujo correcto:

1. `data/input/cost_matrix_economy.csv`, `data/input/cost_matrix_first_class.csv` y `data/input/time_matrix.csv` se cargan al backend.
2. Se transforman en `route_edges` (PostgreSQL) y matrices crudas en Mongo (NODE_3).
3. Frontend consume el endpoint:
   - `GET /api/v1/routes/optimal?origin=XXX&destination=YYY`
4. Ese endpoint aplica Dijkstra sobre `route_edges` y devuelve:
   - ruta directa o con escalas
   - costo total economy
   - costo total first class
   - tiempo total
   - segmentos

## Aeropuertos actualmente modelados en la red

ATL, PEK, DXB, TYO, LON, LAX, PAR, FRA, IST, SIN, MAD, AMS, DFW, CAN, SAO

## Rutas directas actuales por origen

- ATL -> TYO, LAX, FRA, SIN, MAD, DFW, SAO
- PEK -> DXB, TYO, LON, PAR, SIN, MAD, AMS, DFW, CAN, SAO
- DXB -> PEK, TYO, LON, LAX, PAR, FRA, IST, SIN, AMS, DFW, CAN, SAO
- TYO -> ATL, PEK, DXB, LON, LAX, PAR, IST, SIN, MAD, DFW, CAN
- LON -> ATL, DXB, TYO, LAX, PAR, FRA, IST, MAD, AMS, CAN, SAO
- LAX -> ATL, PEK, DXB, TYO, PAR, FRA, IST, SIN, AMS, DFW, CAN
- PAR -> ATL, DXB, TYO, LAX, FRA, IST, SIN, MAD, AMS, CAN, SAO
- FRA -> PEK, DXB, TYO, LON, LAX, PAR, IST, SIN, DFW, CAN
- IST -> PEK, DXB, TYO, LAX, FRA, SIN, MAD, AMS, DFW, CAN, SAO
- SIN -> PEK, TYO, LON, PAR, IST, MAD, DFW
- MAD -> DXB, LAX, PAR, FRA, IST, SIN, AMS, DFW, CAN, SAO
- AMS -> ATL, PEK, DXB, TYO, LON, LAX, FRA, IST, SIN, MAD, DFW, CAN, SAO
- DFW -> ATL, DXB, LAX, PAR, IST, MAD, AMS, CAN, SAO
- CAN -> ATL, PEK, DXB, TYO, LON, LAX, PAR, IST, SIN, AMS, DFW, SAO
- SAO -> ATL, PEK, TYO, LON, PAR, FRA, IST, MAD, AMS, DFW, CAN

## Lineamientos para UX de compra (estilo aerolinea real)

- Buscar primero rutas por `routes/optimal`.
- Mostrar opciones por criterio (LOWEST_COST / LOWEST_TIME).
- Por cada segmento, resolver vuelos operativos con `flights/search`.
- Permitir seleccionar un vuelo real por tramo.
- Luego pasar a seleccion de asiento y reserva/compra.
- Si no hay vuelo para un tramo, mostrar "sin disponibilidad operativa" y no romper el flujo.
