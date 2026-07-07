import sys
import os
import csv
from dotenv import load_dotenv

# Add backend directory to sys.path to allow import of app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import get_db_connection

def reconcile_data():
    csv_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Personal_information.csv")
    if not os.path.exists(csv_path):
        print(f"Error: {csv_path} no encontrado.")
        return

    print(f"Leyendo datos maestros de {csv_path}...")
    master_data = {}
    with open(csv_path, 'r', encoding='utf-8', errors='ignore') as f:
        reader = csv.DictReader(f)
        for row in reader:
            pid = row.get('ID', '').strip()
            if pid:
                master_data[pid] = row.get('departamento', '').strip()

    print(f"Sincronizando {len(master_data)} registros con la base de datos...")
    
    conn = get_db_connection()
    cur = conn.cursor()
    
    updated_count = 0
    try:
        for pid, departamento in master_data.items():
            if not departamento: continue
            
            cur.execute(
                "UPDATE integrantes SET departamento = %s WHERE id = %s AND (departamento IS NULL OR departamento = '' OR departamento = 'Sin Facultad')",
                (departamento, pid)
            )
            if cur.rowcount > 0:
                updated_count += 1
        
        conn.commit()
        print(f"Sincronización completada. Se actualizaron {updated_count} integrantes.")
    except Exception as e:
        conn.rollback()
        print(f"Error durante la sincronización: {e}")
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    reconcile_data()
