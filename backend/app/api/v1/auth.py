from fastapi import APIRouter, HTTPException
from psycopg2.extras import RealDictCursor
from app.core.database import get_db_connection
from app.core.security import verify_password, create_access_token

router = APIRouter()

@router.post("/auth/login")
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
