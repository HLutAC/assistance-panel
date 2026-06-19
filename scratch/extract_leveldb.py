import os
import re

db_dir = "/home/lut/.config/chromium/Default/Local Storage/leveldb"
if not os.path.exists(db_dir):
    print("El directorio de LevelDB no existe.")
    exit(1)

print(f"Buscando en {db_dir}...")
for filename in os.listdir(db_dir):
    if filename.endswith(".log") or filename.endswith(".ldb"):
        filepath = os.path.join(db_dir, filename)
        try:
            with open(filepath, 'rb') as f:
                content = f.read()
                # Buscar patrones de texto legible que contengan user y pass
                matches = re.findall(b'device_creds.*?}', content)
                for match in matches:
                    try:
                        decoded = match.decode('utf-8', errors='ignore')
                        print(f"Encontrado en {filename}: {decoded}")
                    except Exception:
                        pass
        except Exception as e:
            print(f"Error leyendo {filename}: {e}")
