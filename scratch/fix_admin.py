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
    # 1. Revertir nombre: lutario -> admin
    print("Revirtiendo nombre de usuario: lutario -> admin...")
    cur.execute("UPDATE usuarios SET username = %s WHERE username = %s", ("admin", "lutario"))
    
    # 2. Actualizar contraseña del admin a 'lutario'
    print("Actualizando contraseña de 'admin'...")
    new_hashed = get_password_hash("lutario")
    cur.execute("UPDATE usuarios SET hashed_password = %s WHERE username = %s", (new_hashed, "admin"))
    
    conn.commit()
    print("¡Usuario admin restaurado y contraseña actualizada correctamente!")

except Exception as e:
    print(f"Error: {e}")
    conn.rollback()
finally:
    cur.close()
    conn.close()
