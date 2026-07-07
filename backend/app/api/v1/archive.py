from fastapi import APIRouter, Depends
from app.core.database import get_db_connection
from app.api.deps import get_current_user

router = APIRouter()

@router.post("/data/archive")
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
