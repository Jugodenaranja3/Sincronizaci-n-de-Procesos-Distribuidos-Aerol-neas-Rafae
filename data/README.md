# Datos del proyecto

## Vuelos (obligatorio para carga)

- **`02 - Practica 3 Dataset Flights.csv`** — dataset oficial de la práctica. Columnas: `flight_date`, `flight_time`, `origin`, `destination`, `aircraft_id`, `status`, `gate`.

La fecha y hora del CSV se interpretan como **UTC** al construir `scheduledDepartureDateTimeUtcMs` en base de datos.

Los códigos de vuelo internos se generan como `ARP0000001`, `ARP0000002`, … según el orden de filas del archivo. El campo `aircraft_id` del CSV se guarda en PostgreSQL como `aircraft_fleet_id` (no implica matrícula física encadenable). Solo si `PRACTICA_MAP_AIRCRAFT_ID_TO_REGISTRATION` en `config/app_settings.py` es `True` se copia además a `aircraft_registration` para pruebas de cadena de rutas.

## Matrices (opcional)

La carpeta `input/` puede contener CSV de costes y tiempos entre aeropuertos. Si existen los tres archivos (`cost_matrix_economy.csv`, `cost_matrix_first_class.csv`, `time_matrix.csv`), sus valores se aplican **solo** a pares `(origen, destino)` que también aparezcan en el dataset de vuelos. El resto de pares usa los valores sintéticos definidos en `config/app_settings.py`.
