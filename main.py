from fastapi import FastAPI, Query, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import psycopg2
from psycopg2.extras import RealDictCursor
import os
import shutil
from dotenv import load_dotenv
from typing import List, Optional
import json
from datetime import datetime
import requests
from requests.auth import HTTPDigestAuth
import socket
from jose import JWTError, jwt
import bcrypt
from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends
from datetime import timedelta
from fastapi import Response
from report_generator import generate_pdf_report
import threading
import time



# Cargar configuración de dispositivos desde JSON
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "devices.json")
with open(CONFIG_FILE, 'r') as f:
    DEVICES_CONFIG = json.load(f)

# Flattened list for status checks
ALL_IPS = [item['ip'] for group in DEVICES_CONFIG for item in group['items']]

# Importar el procesador modular
from data_processor import process_file

load_dotenv()

app = FastAPI(title="SmartAccess API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def start_hikvision_sync_worker():
    def worker_loop():
        # Esperar a que el servidor inicie
        time.sleep(5)
        while True:
            if os.getenv("HIKVISION_AUTO_SYNC", "true").lower() == "true":
                try:
                    interval = int(os.getenv("HIKVISION_AUTO_SYNC_INTERVAL", "30"))
                    print(f"[Sync Worker] Iniciando sincronización automática (últimos {interval} minutos)...")
                    from hikvision_sync import sync_all_devices
                    res = sync_all_devices(duration_minutes=interval + 5)
                    print(f"[Sync Worker] Resultado: {res}")
                except Exception as e:
                    print(f"[Sync Worker] Error en loop: {e}")
            else:
                interval = 30
            
            interval_sec = int(os.getenv("HIKVISION_AUTO_SYNC_INTERVAL", "30")) * 60
            time.sleep(interval_sec)

    t = threading.Thread(target=worker_loop, daemon=True)
    t.start()

@app.on_event("startup")
def startup_event():
    start_hikvision_sync_worker()

# Directorio para archivos subidos
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Auth Config
SECRET_KEY = os.getenv("SECRET_KEY", "polaris-super-secret-key-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 600 # 10 hours

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

def verify_password(plain_password, hashed_password):
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=401,
        detail="No se pudo validar las credenciales",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        return username
    except JWTError:
        raise credentials_exception


def get_db_connection():
    # Usar ruta absoluta dinámica para el socket de PG
    default_host = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pgdata/tmp")
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "smartaccess_db"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", default_host),
        port=os.getenv("DB_PORT", "5433")
    )

def get_search_filter(search: Optional[str], params: list):
    if not search:
        return ""
    params.extend([f"%{search}%"] * 4)
    return "AND (i.nombre ILIKE %s OR i.apellido ILIKE %s OR i.id::text ILIKE %s OR i.departamento ILIKE %s)"

@app.post("/api/auth/login")
def login(data: dict):
    username = data.get("username")
    password = data.get("password")
    
    if not username or not password:
        raise HTTPException(status_code=400, detail="Usuario y contraseña requeridos")
        
    conn = get_db_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT * FROM usuarios WHERE username = %s", (username,))
        user = cur.fetchone()
        
        if not user or not verify_password(password, user['hashed_password']):
            raise HTTPException(status_code=401, detail="Credenciales incorrectas")
            
        access_token = create_access_token(data={"sub": user['username']})
        return {
            "access_token": access_token, 
            "token_type": "bearer",
            "user": {
                "username": user['username'],
                "nombre": user['nombre_completo']
            }
        }
    finally:
        cur.close(); conn.close()

@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...), current_user: str = Depends(get_current_user)):

    if not file.filename.endswith('.csv'):
        raise HTTPException(status_code=400, detail="Solo se permiten archivos CSV")
    
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        # Procesar el archivo inmediatamente
        result = process_file(file_path)
        
        if "error" in result:
            raise HTTPException(status_code=500, detail=result["error"])
            
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/hikvision/sync")
def sync_hikvision(data: dict = None, current_user: str = Depends(get_current_user)):
    try:
        duration = 1440
        if data:
            duration = data.get("duration_minutes", 1440)
        from hikvision_sync import sync_all_devices
        res = sync_all_devices(duration_minutes=duration)
        return {"success": True, **res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/hikvision/raw-events")
def get_raw_hikvision_events(ip: str = "172.18.7.152", duration_minutes: int = 60, current_user: str = Depends(get_current_user)):
    try:
        from hikvision_sync import fetch_isapi_events, get_device_info, load_personal_info
        import os
        from datetime import datetime, timedelta
        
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

@app.get("/api/hikvision/picture")
def get_hikvision_picture(ip: str, url: str, token: str = Query(...)):
    try:
        jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="No autorizado")

    username = os.getenv("HIKVISION_USER", "admin")
    password = os.getenv("HIKVISION_PASSWORD", "Uacces2024.")
    auth = HTTPDigestAuth(username, password)
    try:
        # Check if the URL is from an expected ISAPI device to prevent SSRF
        if "LOCALS/pic" not in url and "172.18.7." not in url:
            raise HTTPException(status_code=400, detail="Invalid picture URL")
            
        response = requests.get(url, auth=auth, timeout=5)
        if response.status_code == 200:
            return Response(content=response.content, media_type="image/jpeg")
        else:
            raise HTTPException(status_code=response.status_code, detail="No se pudo obtener la imagen del dispositivo")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/config/devices")
def get_devices_config(current_user: str = Depends(get_current_user)):

    return DEVICES_CONFIG

@app.get("/api/config/departamentos")
def get_departamentos(current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor()
    try:
        cur.execute("SELECT DISTINCT departamento FROM integrantes WHERE departamento IS NOT NULL AND departamento != '' ORDER BY departamento")
        return ["Todas"] + [r[0] for r in cur.fetchall()]
    finally:
        cur.close(); conn.close()

@app.get("/api/devices/status")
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

@app.get("/api/summary")
def get_summary(fecha: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        params = []
        if fecha:
            date_filter = "WHERE timestamp::date = %s"
            params.append(fecha)
        else:
            date_filter = ""
            
        cur.execute("SELECT COUNT(*) as total FROM eventos")
        total_raw = cur.fetchone()['total']
        
        base_query_clean = f"""
        WITH deduplicated AS (
            SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
            FROM eventos {date_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d", params)
        total_clean = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d WHERE tipo_movimiento = 'INGRESO'", params)
        ingresos = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d WHERE tipo_movimiento = 'SALIDA'", params)
        salidas = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(DISTINCT person_id) as total FROM ({base_query_clean}) as d", params)
        usuarios = cur.fetchone()['total']
        
        return {
            "total_raw": total_raw, 
            "total_clean": total_clean, 
            "ingresos": ingresos, 
            "salidas": salidas, 
            "usuarios_unicos": usuarios,
            "eliminados": total_raw - total_clean
        }
    finally:
        cur.close(); conn.close()

@app.get("/api/events/drill-down")
def get_drill_down_events(
    hour: int, 
    fecha: Optional[str] = None, 
    search: Optional[str] = None,
    global_search: Optional[str] = None,
    page: int = 1,
    size: int = 20,
    current_user: str = Depends(get_current_user)
):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        offset = (page - 1) * size
        params = [hour]
        date_filter = "AND timestamp::date = %s" if fecha else ""
        if fecha: params.append(fecha)
        
        s = search or global_search
        search_filter = get_search_filter(s, params)

        # Base query with deduplication logic
        base_query = f"""
            SELECT e.*, i.nombre, i.apellido, i.departamento,
                   LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            LEFT JOIN integrantes i ON e.person_id = i.id
            WHERE EXTRACT(HOUR FROM timestamp) = %s {date_filter} {search_filter}
        """

        # Count total after deduplication
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query}) as d WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'", params)
        total = cur.fetchone()['total']

        # Get paginated items
        query = f"""
            SELECT person_id, person_id as "ID", nombre, apellido, departamento, tipo_movimiento, carril, timestamp::text as t
            FROM ({base_query}) as d
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
            LIMIT %s OFFSET %s;
        """
        cur.execute(query, (*params, size, offset))
        return {"items": cur.fetchall(), "total": total}
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/hourly-departamento")
def get_hourly_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
            
        query = f"""
        SELECT 
            EXTRACT(HOUR FROM timestamp) as hora,
            i.departamento,
            COUNT(*) as value
        FROM eventos e
        JOIN integrantes i ON e.person_id = i.id
        WHERE tipo_movimiento = 'INGRESO' {date_filter} {search_filter}
        GROUP BY hora, i.departamento
        ORDER BY hora;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/duration-hourly-departamento")
def get_duration_hourly_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e1.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
            
        query = f"""
        WITH durations AS (
            SELECT 
                e1.person_id,
                i.departamento,
                EXTRACT(HOUR FROM e1.timestamp) as hora_ingreso,
                EXTRACT(EPOCH FROM (e2.timestamp - e1.timestamp))/3600 as horas
            FROM eventos e1
            JOIN eventos e2 ON e1.person_id = e2.person_id 
                AND e2.timestamp > e1.timestamp 
                AND e2.timestamp - e1.timestamp < interval '14 hours'
            JOIN integrantes i ON e1.person_id = i.id
            WHERE e1.tipo_movimiento = 'INGRESO' 
              AND e2.tipo_movimiento = 'SALIDA'
              {date_filter} {search_filter}
        )
        SELECT 
            hora_ingreso as hora,
            departamento,
            AVG(horas) as value
        FROM durations
        GROUP BY hora, departamento
        ORDER BY hora;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/hourly")
def get_hourly_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        
        query = f"""
        SELECT 
            EXTRACT(HOUR FROM timestamp) as h,
            COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos,
            COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas
        FROM ({base_query}) as d
        GROUP BY h
        ORDER BY h;
        """
        cur.execute(query, params)
        res = cur.fetchall()
        
        data = []
        counts = {int(r['h']): r for r in res}
        for i in range(24):
            if i in counts:
                data.append({"hora": f"{i:02d}:00", "ingresos": counts[i]['ingresos'], "salidas": counts[i]['salidas']})
            else:
                data.append({"hora": f"{i:02d}:00", "ingresos": 0, "salidas": 0})
        return data
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/lane")
def get_lane_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT carril as name, COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos, COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas FROM ({base_query}) as d WHERE carril != 'Desconocido' GROUP BY carril;", params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/pie")
def get_pie_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos, COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas FROM ({base_query}) as d", params)
        res = cur.fetchone()
        return [
            {"name": "Ingresos", "value": res['ingresos'] or 0},
            {"name": "Salidas", "value": res['salidas'] or 0}
        ]
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/heatmap")
def get_heatmap_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT timestamp::date::text as fecha, EXTRACT(HOUR FROM timestamp) as hora, COUNT(*) as value FROM ({base_query}) as d GROUP BY fecha, hora ORDER BY fecha DESC, hora LIMIT 500;", params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/departamento")
def get_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"""
            SELECT i.departamento as name, COUNT(*) as value 
            FROM ({base_query}) as d 
            JOIN integrantes i ON d.person_id = i.id 
            WHERE i.departamento IS NOT NULL AND i.departamento != ''
            GROUP BY i.departamento 
            ORDER BY value DESC;
        """, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/duration")
def get_duration_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
        
        query = f"""
        WITH daily_trips AS (
            SELECT 
                e.person_id, 
                e.timestamp::date as fecha,
                MIN(e.timestamp) as start_time,
                MAX(e.timestamp) as end_time
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
            GROUP BY e.person_id, fecha
            HAVING MIN(e.timestamp) != MAX(e.timestamp)
        )
        SELECT 
            EXTRACT(HOUR FROM start_time) as hora,
            AVG(EXTRACT(EPOCH FROM (end_time - start_time))/3600) as avg_hours
        FROM daily_trips
        GROUP BY hora
        ORDER BY hora;
        """
        cur.execute(query, params); results = cur.fetchall()
        
        full_duration = []
        res_map = {int(r['hora']): r for r in results}
        for h in range(24):
            if h in res_map:
                full_duration.append({
                    "hora": f"{h:02d}:00", 
                    "horas": round(float(res_map[h]['avg_hours']), 2)
                })
            else:
                full_duration.append({"hora": f"{h:02d}:00", "horas": 0})
        return full_duration
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/duration-departamento")
def get_duration_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
        
        query = f"""
        WITH user_daily_duration AS (
            SELECT 
                e.person_id, 
                e.timestamp::date as fecha,
                i.departamento,
                EXTRACT(EPOCH FROM (MAX(e.timestamp) - MIN(e.timestamp)))/3600 as hours
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
            GROUP BY e.person_id, fecha, i.departamento
            HAVING COUNT(*) > 1
        )
        SELECT 
            departamento as name,
            AVG(hours) as value
        FROM user_daily_duration
        GROUP BY departamento
        ORDER BY value DESC;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/summary-stats")
def get_summary_stats(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        # Peak Hour
        cur.execute(f"SELECT EXTRACT(HOUR FROM timestamp) as hora, COUNT(*) as count FROM ({base_query}) as d GROUP BY hora ORDER BY count DESC LIMIT 1", params)
        peak = cur.fetchone()
        
        # Unique Users
        cur.execute(f"SELECT COUNT(DISTINCT person_id) as count FROM ({base_query}) as d", params)
        users = cur.fetchone()

        return {
            "peak_hour": f"{int(peak['hora'] or 0):02d}:00" if peak else "N/A",
            "unique_users": users['count'] if users else 0
        }
    finally:
        cur.close(); conn.close()

@app.get("/api/charts/sequence")
def get_sequence_chart(current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT person_id, count(*) as count FROM eventos GROUP BY person_id ORDER BY count DESC LIMIT 10;")
        top_uids = cur.fetchall(); sequences = []
        for row in top_uids:
            uid = row['person_id']
            cur.execute("SELECT nombre, apellido FROM integrantes WHERE id = %s", (uid,))
            user = cur.fetchone()
            base_query = """
            WITH deduplicated AS (
                SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
                FROM eventos WHERE person_id = %s
            )
            SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            """
            cur.execute(f"SELECT timestamp::text as t, CASE WHEN tipo_movimiento = 'INGRESO' THEN 1 ELSE -1 END as tipo, tipo_movimiento as label FROM ({base_query}) as d ORDER BY timestamp ASC, id ASC LIMIT 50;", (uid,))
            evts = cur.fetchall()
            sequences.append({"id": uid, "nombre": f"{user['nombre']} {user['apellido']}", "eventos": evts})
        return sequences
    finally:
        cur.close(); conn.close()

@app.get("/api/personas")
def get_personas(
    page: int = 1, 
    size: int = 50, 
    search: Optional[str] = None, 
    departamento: Optional[str] = None,
    fecha: Optional[str] = None,
    person_id: Optional[str] = None,
    clean: bool = False,
    current_user: str = Depends(get_current_user)
):

    offset = (page - 1) * size; conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        query_parts = []
        params = []
        
        if search:
            query_parts.append("(nombre ILIKE %s OR apellido ILIKE %s OR id ILIKE %s)")
            params.extend([f"%{search}%"] * 3)
            
        if departamento and departamento != "Todas":
            query_parts.append("departamento = %s")
            params.append(departamento)
            
        if person_id:
            query_parts.append("id ILIKE %s")
            params.append(f"%{person_id}%")
            
        if fecha:
            query_parts.append("EXISTS (SELECT 1 FROM eventos ev WHERE ev.person_id = integrantes.id AND ev.timestamp::date = %s)")
            params.append(fecha)
            
        filter_sql = ""
        if query_parts:
            filter_sql = "WHERE " + " AND ".join(query_parts)
            
        cur.execute(f"SELECT COUNT(*) as total FROM integrantes {filter_sql}", params)
        total = cur.fetchone()['total']
        
        cur.execute(f"SELECT id as person_id, id as \"ID\", id as id_persona, nombre as \"Nombre\", apellido as \"Apellido\", departamento as \"departamento\" FROM integrantes {filter_sql} ORDER BY id ASC LIMIT %s OFFSET %s", (*params, size, offset))
        personas = cur.fetchall()
        
        for p in personas:
            events_source = "eventos"
            date_filter = ""
            event_params = [p['person_id']]
            
            if fecha:
                date_filter = "AND timestamp::date = %s"
                event_params.append(fecha)

            if clean:
                events_source = f"""(
                    WITH deduplicated AS (
                        SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
                        FROM eventos WHERE person_id = %s {date_filter}
                    )
                    SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
                )"""
            else:
                events_source = f"(SELECT * FROM eventos WHERE person_id = %s {date_filter})"
            
            cur.execute(f"SELECT timestamp::date::text as f, timestamp::time::text as \"Hora\", tipo_movimiento as \"Movimiento\", carril as \"Carril\" FROM {events_source} as e ORDER BY timestamp DESC, id DESC", event_params)
            evts = cur.fetchall()
            
            grouped = {}
            for e in evts:
                d = e['f']
                if d not in grouped: grouped[d] = []
                grouped[d].append(e)
            p['EventosPorFecha'] = grouped
            
        return {"items": personas, "total": total, "page": page, "size": size}
    finally:
        cur.close(); conn.close()

@app.put("/api/personas/{id_persona}")
def update_persona(id_persona: str, data: dict, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor()
    try:
        nombre = data.get('Nombre')
        departamento = data.get('departamento')
        
        if not nombre or not departamento:
            raise HTTPException(status_code=400, detail="Nombre y Escuela son requeridos")
            
        cur.execute("UPDATE integrantes SET nombre = %s, departamento = %s WHERE id = %s", (nombre, departamento, id_persona))
        conn.commit()
        return {"status": "success"}
    finally:
        cur.close(); conn.close()

@app.post("/api/personas/normalize-departamento")
def normalize_departamento(data: dict, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor()
    try:
        old_name = data.get('old_name')
        new_name = data.get('new_name')
        
        if not old_name or not new_name:
            raise HTTPException(status_code=400, detail="old_name y new_name son requeridos")
            
        cur.execute("UPDATE integrantes SET departamento = %s WHERE departamento = %s", (new_name, old_name))
        conn.commit()
        return {"status": "success", "updated_count": cur.rowcount}
    finally:
        cur.close(); conn.close()

@app.post("/api/data/archive")
def archive_old_data(current_user: str = Depends(get_current_user)):

    """Mueve datos anteriores al 14 de abril a la tabla de archivo."""
    conn = get_db_connection(); cur = conn.cursor()
    try:
        # Asegurar que existe la tabla de archivo
        cur.execute("""
            CREATE TABLE IF NOT EXISTS eventos_archivo AS 
            SELECT * FROM eventos WHERE 1=0
        """)
        
        # Mover datos
        cur.execute("""
            WITH deleted AS (
                DELETE FROM eventos 
                WHERE timestamp < '2026-04-14'
                RETURNING *
            )
            INSERT INTO eventos_archivo SELECT * FROM deleted;
        """)
        conn.commit()
        return {"status": "success", "archived_count": cur.rowcount}
    finally:
        cur.close(); conn.close()

@app.get("/api/reports/individual")
def get_individual_report(person_id: str, fecha: Optional[str] = None, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT id, nombre, apellido, departamento FROM integrantes WHERE id = %s", (person_id,))
        person = cur.fetchone()
        if not person:
            return {"error": "Persona no encontrada"}
        
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = [person_id]
        if fecha: params.append(fecha)
        
        # Stats
        cur.execute(f"SELECT tipo_movimiento, COUNT(*) as total FROM eventos WHERE person_id = %s {date_filter} GROUP BY tipo_movimiento", params)
        stats_raw = cur.fetchall()
        stats = {"ingresos": 0, "salidas": 0}
        for s in stats_raw:
            if s['tipo_movimiento'] == 'INGRESO': stats['ingresos'] = s['total']
            if s['tipo_movimiento'] == 'SALIDA': stats['salidas'] = s['total']
            
        # Events (deduplicated)
        query = f"""
            WITH deduplicated AS (
                SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
                FROM eventos WHERE person_id = %s {date_filter}
            )
            SELECT person_id, tipo_movimiento, carril, timestamp::text as t
            FROM deduplicated
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
        """
        cur.execute(query, params)
        events = cur.fetchall()
        
        return {"person": person, "stats": stats, "events": events}
    finally:
        cur.close(); conn.close()

@app.get("/api/reports/global-events")
def get_global_report_events(fecha: Optional[str] = None, limit: int = 200, current_user: str = Depends(get_current_user)):

    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "WHERE timestamp::date = %s" if fecha else ""
        params = [fecha] if fecha else []
        
        query = f"""
            WITH deduplicated AS (
                SELECT e.*, i.nombre, i.apellido, 
                       LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
                FROM eventos e
                LEFT JOIN integrantes i ON e.person_id = i.id
                {date_filter}
            )
            SELECT person_id, nombre, apellido, tipo_movimiento, carril, timestamp::text as t
            FROM deduplicated
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
            LIMIT %s
        """
        cur.execute(query, (*params, limit))
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@app.post("/api/reports/pdf")
async def get_pdf_report(data: dict, current_user: str = Depends(get_current_user)):
    try:
        data_type = data.get('data_type', 'global')
        summary = data.get('summary', {})
        charts = data.get('charts', {})
        selected_date = data.get('selected_date', '')
        individual_data = data.get('individual_data')
        global_events = data.get('global_events', [])
        
        pdf_bytes = generate_pdf_report(
            data_type, 
            summary, 
            charts, 
            selected_date, 
            individual_data, 
            global_events
        )
        
        return Response(
            content=pdf_bytes, 
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline",
                "Cache-Control": "no-cache"
            }
        )

    except Exception as e:
        print(f"Error generating PDF: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

