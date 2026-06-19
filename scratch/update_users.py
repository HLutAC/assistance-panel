import bcrypt
import psycopg2
import os

def get_password_hash(password):
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

# Configuración de conexión
db_path = "/home/lut/Escritorio/Fortinet/informes/.pgdata/tmp"
conn = psycopg2.connect(
    dbname="smartaccess_db",
    user="lut",
    host=db_path,
    port="5433"
)
cur = conn.cursor()

try:
    # 1. Renombrar admin a lutario
    print("Actualizando usuario admin a lutario...")
    cur.execute("UPDATE usuarios SET username = %s WHERE username = %s", ("lutario", "admin"))
    
    # 2. Agregar nuevos usuarios
    new_users = [
        ("Rector", "Rectorado2026@", "Rector"),
        ("Vacademico", "Vacademico2026@", "Vicerrector Académico"),
        ("Vinvestigacion", "Vinvestigacion2026@", "Vicerrector de Investigación")
    ]
    
    for username, password, nombre in new_users:
        print(f"Agregando usuario: {username}...")
        hashed = get_password_hash(password)
        cur.execute(
            "INSERT INTO usuarios (username, hashed_password, nombre_completo) VALUES (%s, %s, %s) ON CONFLICT (username) DO NOTHING",
            (username, hashed, nombre)
        )
    
    conn.commit()
    print("¡Usuarios actualizados correctamente!")

except Exception as e:
    print(f"Error: {e}")
    conn.rollback()
finally:
    cur.close()
    conn.close()
