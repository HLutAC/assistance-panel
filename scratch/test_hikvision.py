import sys
import os
from datetime import datetime
from psycopg2 import extras

# Añadir el directorio padre al path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hikvision_sync

def test_timezone():
    print("--- Probando zona horaria local ---")
    offset = hikvision_sync.get_local_tz_offset()
    print(f"Offset local detectado: {offset}")
    now = datetime.now()
    print(f"ISO local formateado: {now.strftime('%Y-%m-%dT%H:%M:%S')}{offset}")

def test_device_pings():
    print("\n--- Probando conectividad TCP a los dispositivos ---")
    facial_devices = []
    for group in hikvision_sync.DEVICES_CONFIG:
        if group.get("category") == "Reconocimiento Facial":
            facial_devices.extend(group.get("items", []))
            
    for item in facial_devices:
        name = item.get("name")
        ip = item.get("ip")
        online = hikvision_sync.is_device_online(ip)
        status = "ONLINE" if online else "OFFLINE"
        print(f"Dispositivo: {name:<25} IP: {ip:<15} Estado: {status}")

def run_mock_sync_test():
    print("\n--- Ejecutando prueba de inserción con eventos MOCK ---")
    print("Esta prueba simula una respuesta ISAPI de Hikvision y valida la base de datos.")
    
    # 1. Crear un evento simulado
    mock_employee_id = "72816605"  # CESAR HERNANI DIAZ de Personal_information.csv
    mock_event = {
        "employeeNoString": mock_employee_id,
        "time": datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "-05:00",
        "name": "HERNANI DIAZ CESAR",
        "userType": "normal",
        "major": 5,
        "minor": 75
    }
    
    mock_event_2 = {
        "employeeNoString": "99999999",  # ID Inexistente en CSV
        "time": datetime.now().strftime("%Y-%m-%dT%H:%M:%S") + "-05:00",
        "name": "Persona Nueva Test",
        "userType": "normal",
        "major": 5,
        "minor": 75
    }
    
    # Simular una respuesta ISAPI
    mock_response = {
        "AcsEvent": {
            "searchID": "mock-search-id",
            "numOfMatches": 2,
            "totalMatches": 2,
            "InfoList": [mock_event, mock_event_2]
        }
    }
    
    # 2. Cargar mapeos e información personal
    carril, tipo_movimiento, dev_name = hikvision_sync.get_device_info("172.18.7.152")
    print(f"Mapeo de dispositivo 172.18.7.152 -> Carril: {carril}, Movimiento: {tipo_movimiento}")
    
    personal_info = hikvision_sync.load_personal_info()
    print(f"Personal_information.csv cargado. Total registros en caché: {len(personal_info)}")
    
    # 3. Conectar a la base de datos e insertar
    conn = hikvision_sync.get_db_connection()
    cur = conn.cursor()
    
    try:
        integrantes_to_insert = []
        eventos_to_insert = []
        seen_integrante_ids = set()
        
        for event in mock_response["AcsEvent"]["InfoList"]:
            person_id = event["employeeNoString"]
            time_str = event["time"]
            dt = datetime.strptime(time_str[:19], "%Y-%m-%dT%H:%M:%S")
            
            # Buscar en el diccionario personal_info
            if person_id in personal_info:
                nombre = personal_info[person_id]["nombre"]
                apellido = personal_info[person_id]["apellido"]
                escuela = personal_info[person_id]["escuela"]
                print(f"[MOCK] Encontrado en CSV: {person_id} -> {nombre} {apellido} ({escuela})")
            else:
                raw_name = event["name"]
                parts = raw_name.split(" ", 1)
                nombre = parts[0]
                apellido = parts[1] if len(parts) > 1 else ""
                escuela = "Desconocido"
                print(f"[MOCK] Persona nueva (No en CSV): {person_id} -> {nombre} {apellido} (Desconocido)")
                
            if person_id not in seen_integrante_ids:
                integrantes_to_insert.append((person_id, nombre, apellido, escuela))
                seen_integrante_ids.add(person_id)
                
            source = "ISAPI: MOCK_DEVICE"
            eventos_to_insert.append((person_id, dt, tipo_movimiento, carril, source))
            
        # Inserción
        upsert_integrante_sql = """
        INSERT INTO integrantes (id, nombre, apellido, escuela)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (id) DO NOTHING;
        """
        extras.execute_batch(cur, upsert_integrante_sql, integrantes_to_insert)
        
        upsert_evento_sql = """
        INSERT INTO eventos (person_id, timestamp, tipo_movimiento, carril, source_file)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (person_id, timestamp, tipo_movimiento, carril) DO NOTHING;
        """
        extras.execute_batch(cur, upsert_evento_sql, eventos_to_insert)
        conn.commit()
        
        print("✔ Prueba Mock completada exitosamente en la base de datos.")
    except Exception as e:
        conn.rollback()
        print(f"❌ Error en la prueba Mock: {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    print("=== SCRIPT DE PRUEBAS DE INTEGRACIÓN HIKVISION ===")
    test_timezone()
    test_device_pings()
    
    # Si quieres correr la simulación mock contra la DB:
    try:
        run_mock_sync_test()
    except Exception as e:
        print(f"No se pudo completar la prueba de base de datos local (¿PostgreSQL está apagado?): {e}")
