# Mapa de integración entre módulos

```text
config/app_settings.py  ←—— valores de negocio (import único)
        ↑
app/settings.py         ←—— variables de entorno (.env)
        ↑
app/backend_data        ←—— SQLAlchemy + PyMongo, carga CSV, normalización, validación
        ↑
app/backend_business    ←—— (P2) servicios y routers /api/v1/*
```

- **Persona 1** expone fábricas de sesión y cliente Mongo en `backend_data.database`, modelos y repositorio base.
- **Persona 2** no crea nuevos engines; inyecta `Session` o repositorios desde `backend_data`.

Los paquetes `sync_logic` y `sync_runtime` están reservados para el resto del curso; su README indica que están fuera del alcance P1+P2 actual.
