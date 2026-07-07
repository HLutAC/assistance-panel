from fastapi import APIRouter, Depends, HTTPException, Response
from typing import Optional
from psycopg2.extras import RealDictCursor
from app.core.database import get_db_connection
from app.api.deps import get_current_user
from app.services.report_generator import generate_pdf_report

router = APIRouter()

@router.get("/reports/individual")
def get_individual_report(person_id: str, fecha: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT id, nombre, apellido, departamento FROM integrantes WHERE id = %s", (person_id,))
        person = cur.fetchone()
        if not person:
            return {"error": "Persona no encontrada"}
        
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = [person_id]
        if fecha: params.append(fecha)
        
        # Stats
        cur.execute(f"SELECT tipo_movimiento, COUNT(*) as total FROM eventos WHERE person_id = %s {date_filter} GROUP BY tipo_movimiento", params)
        stats_raw = cur.fetchall()
        stats = {"ingresos": 0, "salidas": 0}
        for s in stats_raw:
            if s['tipo_movimiento'] == 'INGRESO': stats['ingresos'] = s['total']
            if s['tipo_movimiento'] == 'SALIDA': stats['salidas'] = s['total']
            
        # Events (deduplicated)
        query = f"""
            WITH deduplicated AS (
                SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
                FROM eventos WHERE person_id = %s {date_filter}
            )
            SELECT person_id, tipo_movimiento, carril, timestamp::text as t
            FROM deduplicated
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
        """
        cur.execute(query, params)
        events = cur.fetchall()
        
        return {"person": person, "stats": stats, "events": events}
    finally:
        cur.close(); conn.close()

@router.get("/reports/global-events")
def get_global_report_events(fecha: Optional[str] = None, limit: int = 200, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "WHERE timestamp::date = %s" if fecha else ""
        params = [fecha] if fecha else []
        
        query = f"""
            WITH deduplicated AS (
                SELECT e.*, i.nombre, i.apellido, 
                       LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
                FROM eventos e
                LEFT JOIN integrantes i ON e.person_id = i.id
                {date_filter}
            )
            SELECT person_id, nombre, apellido, tipo_movimiento, carril, timestamp::text as t
            FROM deduplicated
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
            LIMIT %s
        """
        cur.execute(query, (*params, limit))
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.post("/reports/pdf")
async def get_pdf_report(data: dict, current_user: str = Depends(get_current_user)):
    try:
        data_type = data.get('data_type', 'global')
        summary = data.get('summary', {})
        charts = data.get('charts', {})
        selected_date = data.get('selected_date', '')
        individual_data = data.get('individual_data')
        global_events = data.get('global_events', [])
        
        pdf_bytes = generate_pdf_report(
            data_type, 
            summary, 
            charts, 
            selected_date, 
            individual_data, 
            global_events
        )
        
        return Response(
            content=pdf_bytes, 
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline",
                "Cache-Control": "no-cache"
            }
        )

    except Exception as e:
        print(f"Error generating PDF: {e}")
        raise HTTPException(status_code=500, detail=str(e))
