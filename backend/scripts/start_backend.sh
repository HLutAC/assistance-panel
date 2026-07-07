#!/bin/bash
# Script para iniciar el backend de SmartAccess
# Ejecutar desde la raíz del proyecto (informes/)

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
DB_DIR="$PROJECT_ROOT/database"

echo "Verificando Base de Datos PostgreSQL..."
if ! pg_ctl -D "$DB_DIR/.pgdata" -o "-p 5433 -k $DB_DIR/.pgdata/tmp" status > /dev/null 2>&1; then
    echo "Starting local PostgreSQL instance..."
    pg_ctl -D "$DB_DIR/.pgdata" -l "$DB_DIR/.pgdata/logfile" -o "-p 5433 -k $DB_DIR/.pgdata/tmp" start
    sleep 2
fi

echo "Iniciando Backend FastAPI..."
source "$BACKEND_DIR/venv/bin/activate"
export DB_HOST="$DB_DIR/.pgdata/tmp"

# Iniciar FastAPI (El trap asegura que al cerrar el script, se intente cerrar lo demás)
# trap "$SCRIPT_DIR/stop_backend.sh" EXIT # Opcional: auto-stop al cerrar terminal

cd "$BACKEND_DIR"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
