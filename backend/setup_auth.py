import sys
import os
import bcrypt
import time
from dotenv import load_dotenv

# Add backend directory to sys.path to allow import of app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import get_db_connection

def setup_auth():
    conn = None
    retries = 15
    delay = 3
    for i in range(retries):
        try:
            conn = get_db_connection()
            break
        except Exception as e:
            if i == retries - 1:
                print(f"Error: No se pudo conectar a la base de datos tras {retries} intentos: {e}")
                sys.exit(1)
            print(f"Base de datos no disponible todavía (intento {i+1}/{retries}). Reintentando en {delay} segundos...")
            time.sleep(delay)

    cur = conn.cursor()
    try:
        # 1. Crear tabla de usuarios
        cur.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                nombre_completo TEXT
            );
        """)
        cur.execute("ALTER TABLE usuarios ENABLE ROW LEVEL SECURITY;")
        
        # 2. Verificar si existe admin
        cur.execute("SELECT id FROM usuarios WHERE username = 'admin';")
        if not cur.fetchone():
            print("Creando usuario administrador por defecto...")
            password = "admin123".encode('utf-8')
            hashed_pw = bcrypt.hashpw(password, bcrypt.gensalt()).decode('utf-8')
            cur.execute("""
                INSERT INTO usuarios (username, hashed_password, nombre_completo)
                VALUES (%s, %s, %s);
            """, ("admin", hashed_pw, "Administrador del Sistema"))
            print("Usuario 'admin' creado con éxito (pass: admin123).")
        else:
            print("El usuario 'admin' ya existe.")
            
        conn.commit()
    except Exception as e:
        print(f"Error: {e}")
        conn.rollback()
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    setup_auth()
