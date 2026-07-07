from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from psycopg2.extras import RealDictCursor
from app.core.database import get_db_connection
from app.api.deps import get_current_user

router = APIRouter()

@router.get("/personas")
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

@router.put("/personas/{id_persona}")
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

@router.post("/personas/normalize-departamento")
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
