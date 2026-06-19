import os
import csv
import json
import uuid
import time
import socket
import psycopg2
from psycopg2 import extras
from datetime import datetime, timedelta
import requests
from requests.auth import HTTPDigestAuth
from dotenv import load_dotenv

# Cargar variables de entorno
load_dotenv()

# Cargar configuración de dispositivos
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "devices.json")
DEVICES_CONFIG = []
if os.path.exists(CONFIG_FILE):
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        DEVICES_CONFIG = json.load(f)

def get_db_connection():
    default_host = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".pgdata/tmp")
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "smartaccess_db"),
        user=os.getenv("DB_USER", "admin"),
        password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", default_host),
        port=os.getenv("DB_PORT", "5433")
    )

def parse_device_info(name):
    name_upper = name.upper()
    carril = "01"
    if "02" in name_upper or "CARRIL 02" in name_upper:
        carril = "02"
    elif "01" in name_upper or "CARRIL 01" in name_upper:
        carril = "01"
    
    tipo_movimiento = "INGRESO"
    if "SALIDA" in name_upper:
        tipo_movimiento = "SALIDA"
    elif "INGRESO" in name_upper:
        tipo_movimiento = "INGRESO"
        
    return carril, tipo_movimiento

def get_device_info(ip):
    for group in DEVICES_CONFIG:
        for item in group['items']:
            if item['ip'] == ip:
                carril, tipo_movimiento = parse_device_info(item['name'])
                return carril, tipo_movimiento, item['name']
    return "Desconocido", "Desconocido", "Dispositivo Desconocido"

def get_local_tz_offset():
    # Devuelve el offset local actual de la máquina (ej: -05:00 o +08:00)
    offset_seconds = -time.timezone if time.daylight == 0 else -time.altzone
    offset_hours = offset_seconds / 3600.0
    hours = int(offset_hours)
    minutes = int((offset_hours - hours) * 60)
    sign = "+" if hours >= 0 else "-"
    return f"{sign}{abs(hours):02d}:{abs(minutes):02d}"

def load_personal_info():
    personal_info_path = os.getenv("PERSONAL_INFO_CSV", "Personal_information.csv")
    personal_info = {}
    if os.path.exists(personal_info_path):
        try:
            with open(personal_info_path, 'r', encoding='utf-8', errors='ignore') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    pid = str(row.get('ID', '')).strip()
                    if pid:
                        personal_info[pid] = {
                            "nombre": row.get('Nombre', '').strip(),
                            "apellido": row.get('Apellido', '').strip(),
                            "departamento": row.get('departamento', row.get('Departamento', '')).strip()
                        }
        except Exception as e:
            print(f"Error cargando Personal_information.csv: {e}")
    return personal_info

def fetch_isapi_events(ip, username, password, start_time, end_time):
    # Formatear timestamps con el offset de zona horaria local
    offset = get_local_tz_offset()
    start_str = start_time.strftime("%Y-%m-%dT%H:%M:%S") + offset
    end_str = end_time.strftime("%Y-%m-%dT%H:%M:%S") + offset
    
    url = f"http://{ip}/ISAPI/AccessControl/AcsEvent?format=json"
    auth = HTTPDigestAuth(username, password)
    search_id = str(uuid.uuid4())
    
    payload = {
        "AcsEventCond": {
            "searchID": search_id,
            "searchResultPosition": 0,
            "maxResults": 1000,
            "major": 5,  # ACS_EVENT_MAJOR_TYPE_EVENT
            "minor": 0,  # Todos los subtipos (tarjeta, cara, qr, etc.)
            "startTime": start_str,
            "endTime": end_str
        }
    }
    
    try:
        # Timeout corto por si el dispositivo está desconectado físicamente
        response = requests.post(url, json=payload, auth=auth, timeout=3.5)
        if response.status_code == 200:
            return response.json()
        else:
            print(f"[{ip}] Error HTTP {response.status_code} al consultar eventos ISAPI.")
            return None
    except requests.exceptions.RequestException as e:
        print(f"[{ip}] Error de conexión: {e}")
        return None

def sync_device_events(ip_address, username, password, duration_minutes=60):
    carril, tipo_movimiento, dev_name = get_device_info(ip_address)
    
    end_time = datetime.now()
    start_time = end_time - timedelta(minutes=duration_minutes)
    
    print(f"Iniciando sincronización para {dev_name} ({ip_address}) desde {start_time.strftime('%H:%M:%S')} hasta {end_time.strftime('%H:%M:%S')}")
    
    response_data = fetch_isapi_events(ip_address, username, password, start_time, end_time)
    if not response_data:
        return 0, 0
        
    acs_event = response_data.get("AcsEvent", {})
    info_list = acs_event.get("InfoList", [])
    if not info_list:
        print(f"[{ip_address}] No se encontraron eventos en este periodo.")
        return 0, 0
        
    personal_info = load_personal_info()
    
    # ── FASE 1: Parseo y filtrado ──
    # Descartar eventos sin ID, sin nombre o con nombre "Desconocido"
    parsed_events = []
    for event in info_list:
        person_id = event.get("employeeNoString")
        if not person_id:
            continue
            
        person_id = str(person_id).strip()
        raw_name = event.get("name", "").strip()
        
        # Filtrar personas desconocidas (sin registro en terminal)
        if not raw_name or raw_name.lower() == "desconocido":
            continue
        
        time_str = event.get("time")
        if not time_str:
            continue
            
        try:
            dt = datetime.strptime(time_str[:19], "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
            
        # Resolver nombre, apellido y departamento desde CSV maestro
        if person_id in personal_info:
            nombre = personal_info[person_id]["nombre"]
            apellido = personal_info[person_id]["apellido"]
            departamento = personal_info[person_id]["departamento"]
        else:
            parts = raw_name.split(" ", 1)
            nombre = parts[0]
            apellido = parts[1] if len(parts) > 1 else ""
            departamento = "Sin registro"
            
        parsed_events.append({
            "person_id": person_id,
            "nombre": nombre,
            "apellido": apellido,
            "departamento": departamento,
            "dt": dt,
            "tipo_movimiento": tipo_movimiento,
            "carril": carril,
        })
    
    if not parsed_events:
        print(f"[{ip_address}] Todos los eventos fueron filtrados (desconocidos). 0 registros válidos.")
        return 0, 0
    
    # ── FASE 2: Ordenar y deduplicar por regla de 5 minutos ──
    # Mismo person_id + mismo tipo_movimiento + mismo carril en menos de 5 min = duplicado
    parsed_events.sort(key=lambda x: (x["person_id"], x["dt"]))
    
    cleaned_events = []
    last_seen = {}  # clave: (person_id, tipo_movimiento, carril) -> último datetime
    for ev in parsed_events:
        key = (ev["person_id"], ev["tipo_movimiento"], ev["carril"])
        if key in last_seen:
            diff_seconds = (ev["dt"] - last_seen[key]).total_seconds()
            if diff_seconds < 300:  # menos de 5 minutos → duplicado
                continue
        last_seen[key] = ev["dt"]
        cleaned_events.append(ev)
    
    conn = get_db_connection()
    cur = conn.cursor()

    # ── FASE 2.5: Filtro de Falsos Positivos (SALIDA sin INGRESO) ──
    final_events = []
    falsos_positivos = 0
    try:
        for ev in cleaned_events:
            if ev["tipo_movimiento"] == "SALIDA":
                check_time = ev["dt"] - timedelta(hours=14)
                
                # Check current batch first
                has_batch_ingreso = any(
                    e["person_id"] == ev["person_id"] and e["tipo_movimiento"] == "INGRESO" and check_time <= e["dt"] <= ev["dt"]
                    for e in cleaned_events
                )
                
                has_db_ingreso = False
                if not has_batch_ingreso:
                    cur.execute("""
                        SELECT 1 FROM eventos 
                        WHERE person_id = %s AND tipo_movimiento = 'INGRESO' AND timestamp >= %s AND timestamp <= %s
                        LIMIT 1
                    """, (ev["person_id"], check_time, ev["dt"]))
                    has_db_ingreso = cur.fetchone() is not None
                    
                if not has_db_ingreso and not has_batch_ingreso:
                    print(f"[{ip_address}] FALSO POSITIVO DESCARTADO: Salida de {ev['person_id']} ({ev['nombre']}) sin Ingreso en últimas 14h.")
                    falsos_positivos += 1
                    continue
                    
            final_events.append(ev)
    except Exception as e:
        print(f"[{ip_address}] Error en filtro de falsos positivos: {e}")
        final_events = cleaned_events # fallback

    descartados = len(info_list) - len(final_events)
    print(f"[{ip_address}] Filtrado: {len(info_list)} crudos → {len(final_events)} limpios ({descartados} descartados, {falsos_positivos} falsos positivos)")
    
    # ── FASE 3: Insertar en PostgreSQL ──
    integrantes_sincronizados = 0
    eventos_sincronizados = 0
    
    try:
        integrantes_to_insert = []
        eventos_to_insert = []
        seen_integrante_ids = set()
        
        for ev in final_events:
            # Integrantes (dedup por ID en el lote)
            if ev["person_id"] not in seen_integrante_ids:
                integrantes_to_insert.append((ev["person_id"], ev["nombre"], ev["apellido"], ev["departamento"]))
                seen_integrante_ids.add(ev["person_id"])
            
            # Eventos
            source = f"ISAPI: {ip_address}"
            eventos_to_insert.append((ev["person_id"], ev["dt"], ev["tipo_movimiento"], ev["carril"], source))
        
        # Upsert integrantes
        if integrantes_to_insert:
            upsert_integrante_sql = """
            INSERT INTO integrantes (id, nombre, apellido, departamento)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING;
            """
            extras.execute_batch(cur, upsert_integrante_sql, integrantes_to_insert)
            integrantes_sincronizados = len(integrantes_to_insert)
            
        # Upsert eventos
        if eventos_to_insert:
            upsert_evento_sql = """
            INSERT INTO eventos (person_id, timestamp, tipo_movimiento, carril, source_file)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (person_id, timestamp, tipo_movimiento, carril) DO NOTHING;
            """
            extras.execute_batch(cur, upsert_evento_sql, eventos_to_insert)
            eventos_sincronizados = len(eventos_to_insert)
            
        conn.commit()
        print(f"[{ip_address}] DB actualizada: {integrantes_sincronizados} integrantes, {eventos_sincronizados} eventos insertados.")
        
    except Exception as e:
        conn.rollback()
        print(f"[{ip_address}] Error al insertar eventos en la base de datos: {e}")
    finally:
        cur.close()
        conn.close()
        
    return integrantes_sincronizados, eventos_sincronizados

def is_device_online(ip):
    # Verifica la conectividad TCP en puertos comunes
    for port in [80, 8000]:
        try:
            with socket.create_connection((ip, port), timeout=0.6):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            continue
    return False

def sync_all_devices(duration_minutes=60):
    username = os.getenv("HIKVISION_USER", "admin")
    password = os.getenv("HIKVISION_PASSWORD", "Uacces2024.")
    
    total_int = 0
    total_evt = 0
    devices_processed = 0
    
    # Filtrar dispositivos de la categoría de Reconocimiento Facial
    facial_devices = []
    for group in DEVICES_CONFIG:
        if group.get("category") == "Reconocimiento Facial":
            facial_devices.extend(group.get("items", []))
            
    for item in facial_devices:
        ip = item.get("ip")
        if not ip:
            continue
            
        if is_device_online(ip):
            try:
                ints, evts = sync_device_events(ip, username, password, duration_minutes)
                total_int += ints
                total_evt += evts
                devices_processed += 1
            except Exception as e:
                print(f"Error sincronizando dispositivo {ip}: {e}")
        else:
            print(f"Dispositivo {item.get('name')} ({ip}) está OFFLINE. Saltando...")
            
    return {
        "devices_processed": devices_processed,
        "integrantes_sincronizados": total_int,
        "eventos_sincronizados": total_evt
    }

if __name__ == "__main__":
    # Prueba de ejecución manual (sincronizar última hora)
    res = sync_all_devices(60)
    print("Sincronización completada:", res)
