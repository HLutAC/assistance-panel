import os
import requests
from requests.auth import HTTPDigestAuth
from datetime import datetime, timedelta
from jose import JWTError, jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from app.core.database import get_db_connection
from app.core.config import SECRET_KEY, ALGORITHM
from app.api.deps import get_current_user
from app.services.hikvision_sync import (
    sync_all_devices,
    fetch_isapi_events,
    get_device_info,
    load_personal_info
)

router = APIRouter()

@router.post("/hikvision/sync")
def sync_hikvision(data: dict = None, current_user: str = Depends(get_current_user)):
    try:
        duration = 1440
        if data:
            duration = data.get("duration_minutes", 1440)
        res = sync_all_devices(duration_minutes=duration)
        return {"success": True, **res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/hikvision/raw-events")
def get_raw_hikvision_events(ip: str = "172.18.7.152", duration_minutes: int = 60, current_user: str = Depends(get_current_user)):
    try:
        username = os.getenv("HIKVISION_USER", "admin")
        password = os.getenv("HIKVISION_PASSWORD", "Uacces2024.")
        
        end_time = datetime.now()
        start_time = end_time - timedelta(minutes=duration_minutes)
        
        raw_data = fetch_isapi_events(ip, username, password, start_time, end_time)
        if not raw_data:
            raise HTTPException(status_code=500, detail="No se pudo obtener respuesta del terminal biométrico.")
        
        info_list = raw_data.get("AcsEvent", {}).get("InfoList", [])
        carril, tipo_movimiento, dev_name = get_device_info(ip)
        personal_info = load_personal_info()
        
        # 1. Filtrar: descartar eventos sin employeeNoString o con nombre "Desconocido"
        filtered = []
        for event in info_list:
            person_id = event.get("employeeNoString")
            if not person_id:
                continue
            person_id = str(person_id).strip()
            raw_name = event.get("name", "").strip()
            if not raw_name or raw_name.lower() == "desconocido":
                continue
            time_str = event.get("time")
            if not time_str:
                continue
            try:
                dt = datetime.strptime(time_str[:19], "%Y-%m-%dT%H:%M:%S")
            except Exception:
                continue
            
            # Resolver nombre/apellido/departamento desde CSV
            if person_id in personal_info:
                nombre = personal_info[person_id]["nombre"]
                apellido = personal_info[person_id]["apellido"]
                departamento = personal_info[person_id]["departamento"]
            else:
                parts = raw_name.split(" ", 1)
                nombre = parts[0]
                apellido = parts[1] if len(parts) > 1 else ""
                departamento = "Sin registro"
            
            filtered.append({
                "person_id": person_id,
                "nombre": nombre,
                "apellido": apellido,
                "departamento": departamento,
                "timestamp": dt.strftime("%Y-%m-%d %H:%M:%S"),
                "_dt": dt,
                "tipo_movimiento": tipo_movimiento,
                "carril": carril,
                "source_file": f"ISAPI: {ip}",
                "verify_mode": event.get("currentVerifyMode", "-"),
                "raw_name_terminal": raw_name,
                "picture_url": event.get("pictureURL", ""),
            })
        
        # 2. Ordenar por persona + timestamp
        filtered.sort(key=lambda x: (x["person_id"], x["_dt"]))
        
        # 3. Deduplicar por regla de 5 minutos (mismo person_id + mismo tipo_movimiento + mismo carril)
        deduped = []
        last_seen = {}  # key: (person_id, tipo_movimiento, carril) -> last datetime
        for row in filtered:
            key = (row["person_id"], row["tipo_movimiento"], row["carril"])
            if key in last_seen:
                diff = (row["_dt"] - last_seen[key]).total_seconds()
                if diff < 300:  # menos de 5 minutos → duplicado
                    continue
            last_seen[key] = row["_dt"]
            deduped.append(row)
            
        # 4. Filtro Falsos Positivos (Salida sin Ingreso)
        conn = get_db_connection()
        cur = conn.cursor()
        cleaned = []
        try:
            for row in deduped:
                if row["tipo_movimiento"] == "SALIDA":
                    check_time = row["_dt"] - timedelta(hours=14)
                    
                    has_batch_ingreso = any(
                        e["person_id"] == row["person_id"] and e["tipo_movimiento"] == "INGRESO" and check_time <= e["_dt"] <= row["_dt"]
                        for e in deduped
                    )
                    
                    has_db_ingreso = False
                    if not has_batch_ingreso:
                        cur.execute("""
                            SELECT 1 FROM eventos 
                            WHERE person_id = %s AND tipo_movimiento = 'INGRESO' AND timestamp >= %s AND timestamp <= %s
                            LIMIT 1
                        """, (row["person_id"], check_time, row["_dt"]))
                        has_db_ingreso = cur.fetchone() is not None
                        
                    if not has_db_ingreso and not has_batch_ingreso:
                        continue # Descartar falso positivo
                cleaned.append(row)
        finally:
            cur.close()
            conn.close()
        
        # Quitar campo interno _dt antes de responder
        for row in cleaned:
            del row["_dt"]
        
        return {
            "device": dev_name,
            "ip": ip,
            "carril": carril,
            "tipo_movimiento": tipo_movimiento,
            "rango": f"{start_time.strftime('%Y-%m-%d %H:%M')} → {end_time.strftime('%Y-%m-%d %H:%M')}",
            "total_crudo": len(info_list),
            "descartados_desconocido": len(info_list) - len(filtered) + (len(filtered) - len(cleaned)),
            "total_limpio": len(cleaned),
            "eventos": cleaned
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/hikvision/picture")
def get_hikvision_picture(ip: str, url: str, token: str = Query(...)):
    try:
        jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="No autorizado")

    username = os.getenv("HIKVISION_USER", "admin")
    password = os.getenv("HIKVISION_PASSWORD", "Uacces2024.")
    auth = HTTPDigestAuth(username, password)
    try:
        if "LOCALS/pic" not in url and "172.18.7." not in url:
            raise HTTPException(status_code=400, detail="Invalid picture URL")
            
        response = requests.get(url, auth=auth, timeout=5)
        if response.status_code == 200:
            return Response(content=response.content, media_type="image/jpeg")
        else:
            raise HTTPException(status_code=response.status_code, detail="No se pudo obtener la imagen del dispositivo")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
