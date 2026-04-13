# Archivos de entrada (`data/input/`)

## Matrices de coste y tiempo (obligatorias para que existan rutas)

La conectividad entre aeropuertos se define **exclusivamente** por la intersección de
`cost_matrix_economy.csv` y `cost_matrix_first_class.csv`.  Un par
(origen, destino) solo genera una arista `RouteEdge` si aparece con valor no-vacío
en **ambos** archivos de coste.  El archivo de tiempo es complementario.

| Archivo | Columnas esperadas |
|---------|---------------------|
| `cost_matrix_economy.csv` | `originAirportCode`, `destinationAirportCode`, `value` |
| `cost_matrix_first_class.csv` | igual |
| `time_matrix.csv` | igual (`value` = minutos) |

---

## Dataset de pasajeros (`passengers.csv`) — a añadir cuando esté disponible

Este archivo **no está incluido en el repositorio**.  Cuando el equipo lo tenga
preparado, colocarlo aquí como `data/input/passengers.csv` y ejecutar:

```
python scripts/data_load/load_passengers.py
```

### Formato esperado

- Codificación: **UTF-8** (con o sin BOM)
- Separador: coma
- Primera fila: cabecera

| Columna | Obligatorio | Descripción |
|---------|-------------|-------------|
| `passport_number` | sí | Identificador único del pasajero (p.ej. `AB123456`) |
| `full_name` | sí | Nombre completo (p.ej. `Jane Doe`) |
| `email` | no | Correo de contacto; dejar en blanco si no se dispone |

### Ejemplo mínimo

```csv
passport_number,full_name,email
AB123456,Jane Doe,jane@example.com
CD789012,John Smith,
EF345678,María García,maria@example.com
```

### Comportamiento

- La carga es **idempotente**: los pasajeros ya presentes en la BD se saltan por
  `passport_number`; no se duplican ni se sobreescriben.
- Se carga en **NODE_1 y NODE_2** (PostgreSQL).  NODE_3 (MongoDB) no tiene tabla
  de pasajeros.
- El script admite `--passengers-csv <ruta>` para apuntar a otro fichero.
