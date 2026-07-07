import socket
from fastapi import APIRouter, Depends
from app.core.config import DEVICES_CONFIG, ALL_IPS
from app.core.database import get_db_connection
from app.api.deps import get_current_user

router = APIRouter()

@router.get("/config/devices")
def get_devices_config(current_user: str = Depends(get_current_user)):
    return DEVICES_CONFIG

@router.get("/config/departamentos")
def get_departamentos(current_user: str = Depends(get_current_user)):
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT departamento FROM integrantes WHERE departamento IS NOT NULL AND departamento != '' ORDER BY departamento")
        return ["Todas"] + [r[0] for r in cur.fetchall()]
    finally:
        cur.close(); conn.close()

@router.get("/devices/status")
def get_devices_status(current_user: str = Depends(get_current_user)):
    status = {}
    for ip in ALL_IPS:
        is_online = False
        for port in [80, 8000]:
            try:
                with socket.create_connection((ip, port), timeout=0.6):
                    is_online = True
                    break
            except (socket.timeout, ConnectionRefusedError, OSError):
                continue
        status[ip] = "online" if is_online else "offline"
    return status
