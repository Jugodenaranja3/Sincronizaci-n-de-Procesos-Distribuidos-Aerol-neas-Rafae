# Estrategia de Carga de Datos

Este documento describe el proceso de carga de datos inicial para el sistema distribuido de "Aerolíneas Rafael Pabón", una tarea fundamental bajo la responsabilidad de **Persona 1**.

## Objetivo

El objetivo de la carga de datos es establecer un **estado base consistente** en todos los nodos de persistencia del sistema antes de que comiencen las operaciones. Esto garantiza que, aunque los nodos operen de forma independiente, todos partan de la misma "verdad" inicial.

## Script Centralizado

Para evitar inconsistencias y errores manuales, la carga de datos se centraliza en un único script:

-   **Script:** `scripts/data_load/load_all.py`

Este script es el **único punto de entrada** recomendado para poblar las bases de datos. No se deben utilizar los scripts `load_postgres.py` o `load_mongo.py` de forma individual en un entorno de producción o desarrollo estándar.

## Proceso de Carga

El script `load_all.py` orquesta la carga en el siguiente orden:

### 1. Nodos PostgreSQL (NODE_1 y NODE_2)

El script itera sobre las URLs de conexión de ambos nodos PostgreSQL y realiza las siguientes operaciones en cada uno de ellos de forma idéntica:

-   **Creación de Tablas:** Se asegura de que todas las tablas definidas en los modelos de SQLAlchemy (`apps/backend/app/backend_data/models.py`) existan.
-   **Limpieza y Carga de Vuelos:** Elimina los datos existentes en las tablas principales y carga los vuelos desde el archivo `data/02 - Practica 3 Dataset Flights.csv`.
-   **Creación de Aristas de Ruta (`route_edges`):** Analiza los vuelos cargados para construir las conexiones directas entre aeropuertos. Opcionalmente, actualiza los costes y tiempos si se proporcionan las matrices en `data/input/`.
-   **Normalización:** Todos los vuelos con fecha futura se establecen en el estado `SCHEDULED`. Esto es crucial para que la lógica de negocio opere correctamente.
-   **Validación de Coherencia:** Se ejecutan validaciones operativas, como la regla de que una aeronave no puede tener vuelos solapados en el tiempo. Los problemas encontrados se imprimen en la consola.
-   **Generación de Asientos:** Para cada vuelo, se crean los registros de asientos correspondientes según la capacidad de la aeronave asignada.

### 2. Nodo MongoDB (NODE_3)

Después de preparar los nodos PostgreSQL, el script se conecta a MongoDB para realizar las siguientes tareas:

-   **Carga de Matrices:** Lee los archivos `cost_matrix_*.csv` y `time_matrix.csv` del directorio `data/input/` y los almacena en colecciones separadas dentro de la base de datos `arp_node3`. Estas matrices son utilizadas por los algoritmos de búsqueda de rutas óptimas.
-   **Creación de Colecciones:** Se asegura de que la colección `distributed_events` exista, aunque la deja vacía. Esta colección será utilizada posteriormente por la lógica de sincronización (Persona 3 y 4).

## ¿Por Qué Cargar los Mismos Datos en Ambos Nodos PostgreSQL?

La decisión de cargar el dataset completo en ambos nodos PostgreSQL (NODE_1 y NODE_2) es deliberada y responde a la arquitectura del sistema en su fase inicial:

-   **Simulación de Nodos Aislados:** El objetivo de la práctica es simular un entorno distribuido donde los nodos pueden operar de forma independiente. Al tener una copia completa de los datos, cada nodo puede atender peticiones de lectura (como búsquedas de vuelos) sin necesidad de consultar al otro.
-   **Base para la Sincronización:** La lógica de sincronización (a implementar por Persona 3 y 4) se encargará de propagar los **cambios** (nuevas reservas, cancelaciones, etc.) que ocurran en un nodo hacia el otro. El estado inicial idéntico es el punto de partida sobre el cual se aplicarán estas actualizaciones.

En un sistema real a gran escala, se podrían emplear estrategias de replicación nativas de la base de datos o particionamiento (sharding), pero para el alcance de este proyecto, una carga inicial idéntica seguida de una sincronización a nivel de aplicación es el enfoque definido.
