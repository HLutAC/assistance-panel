# SmartAccess — Panel de Control de Accesos

Dashboard de monitoreo y gestión para dispositivos de control de acceso.

Este proyecto nació de la necesidad de centralizar y limpiar los registros (logs) que exportan los equipos de control de acceso (como barreras vehiculares, lectores faciales y demás dispositivos). El software de fábrica suele entregar archivos CSV difíciles de analizar de un vistazo, así que se construyó este panel para procesar esos datos, guardarlos de forma estructurada y visualizarlos de manera clara. Se utiliza un filtro de "limpieza" de registros repetidos de una misma persona en un intervalo de 5 minutos.

## Estructura del Proyecto

```
informes/
├── frontend/     # React + Vite + Tailwind CSS v4
├── backend/      # FastAPI + Python
├── database/     # PostgreSQL (schema + data)
├── docker/       # Dockerfiles + docker-compose
└── scratch/      # Scripts de prueba/utilidad
```

### Tecnologías
- **Frontend**: React con Vite y Tailwind CSS v4.
- **Backend**: FastAPI + Python.
- **Base de datos**: PostgreSQL.

### Cómo ejecutarlo
1. **Requisitos**: Python 3.10+ y Node.js.
2. **Setup del Backend**:
   - Dependencias: `cd backend && pip install fastapi uvicorn psycopg2-binary python-dotenv requests`
   - Base de datos: `bash backend/scripts/start_backend.sh` (inicia PostgreSQL + FastAPI)
   - Solo servidor: `cd backend && uvicorn main:app --host 0.0.0.0 --port 8000 --reload`
3. **Setup del Frontend**:
   - Instala los paquetes: `cd frontend && npm install`
   - Inicia el proyecto: `npm run dev`
4. **Detener todo**: `bash backend/scripts/stop_backend.sh`