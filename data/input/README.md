# Matrices opcionales (`data/input/`)

No es obligatorio tener archivos aquí para cargar el proyecto: el pipeline de carga genera una arista `RouteEdge` por cada par `(origin, destination)` que aparezca en **`data/02 - Practica 3 Dataset Flights.csv`**, usando costes/tiempos **sintéticos** de `config/app_settings.py` cuando no haya dato en CSV.

Si añades estos tres archivos, sus valores sustituyen a los sintéticos **solo para los pares que existan tanto en las matrices como en los vuelos cargados**:

| Archivo | Columnas esperadas |
|---------|---------------------|
| `cost_matrix_economy.csv` | `originAirportCode`, `destinationAirportCode`, `value` |
| `cost_matrix_first_class.csv` | igual |
| `time_matrix.csv` | igual (`value` = minutos) |

Los archivos de ejemplo con códigos MAD/BCN/SJO son solo una plantilla; no coinciden con los aeropuertos del dataset de práctica salvo que los completes para esos códigos.
