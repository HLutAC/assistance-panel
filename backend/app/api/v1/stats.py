from fastapi import APIRouter, Depends, Query
from typing import Optional
from psycopg2.extras import RealDictCursor
from app.core.database import get_db_connection
from app.api.deps import get_current_user

router = APIRouter()

def get_search_filter(search: Optional[str], params: list):
    if not search:
        return ""
    params.extend([f"%{search}%"] * 4)
    return "AND (i.nombre ILIKE %s OR i.apellido ILIKE %s OR i.id::text ILIKE %s OR i.departamento ILIKE %s)"

@router.get("/summary")
def get_summary(fecha: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        params = []
        if fecha:
            date_filter = "WHERE timestamp::date = %s"
            params.append(fecha)
        else:
            date_filter = ""
            
        cur.execute("SELECT COUNT(*) as total FROM eventos")
        total_raw = cur.fetchone()['total']
        
        base_query_clean = f"""
        WITH deduplicated AS (
            SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
            FROM eventos {date_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d", params)
        total_clean = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d WHERE tipo_movimiento = 'INGRESO'", params)
        ingresos = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query_clean}) as d WHERE tipo_movimiento = 'SALIDA'", params)
        salidas = cur.fetchone()['total']
        
        cur.execute(f"SELECT COUNT(DISTINCT person_id) as total FROM ({base_query_clean}) as d", params)
        usuarios = cur.fetchone()['total']
        
        return {
            "total_raw": total_raw, 
            "total_clean": total_clean, 
            "ingresos": ingresos, 
            "salidas": salidas, 
            "usuarios_unicos": usuarios,
            "eliminados": total_raw - total_clean
        }
    finally:
        cur.close(); conn.close()

@router.get("/events/drill-down")
def get_drill_down_events(
    hour: int, 
    fecha: Optional[str] = None, 
    search: Optional[str] = None,
    global_search: Optional[str] = None,
    page: int = 1,
    size: int = 20,
    current_user: str = Depends(get_current_user)
):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        offset = (page - 1) * size
        params = [hour]
        date_filter = "AND timestamp::date = %s" if fecha else ""
        if fecha: params.append(fecha)
        
        s = search or global_search
        search_filter = get_search_filter(s, params)

        base_query = f"""
            SELECT e.*, i.nombre, i.apellido, i.departamento,
                   LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            LEFT JOIN integrantes i ON e.person_id = i.id
            WHERE EXTRACT(HOUR FROM timestamp) = %s {date_filter} {search_filter}
        """

        cur.execute(f"SELECT COUNT(*) as total FROM ({base_query}) as d WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'", params)
        total = cur.fetchone()['total']

        query = f"""
            SELECT person_id, person_id as "ID", nombre, apellido, departamento, tipo_movimiento, carril, timestamp::text as t
            FROM ({base_query}) as d
            WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            ORDER BY timestamp DESC
            LIMIT %s OFFSET %s;
        """
        cur.execute(query, (*params, size, offset))
        return {"items": cur.fetchall(), "total": total}
    finally:
        cur.close(); conn.close()

@router.get("/charts/hourly-departamento")
def get_hourly_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
            
        query = f"""
        SELECT 
            EXTRACT(HOUR FROM timestamp) as hora,
            i.departamento,
            COUNT(*) as value
        FROM eventos e
        JOIN integrantes i ON e.person_id = i.id
        WHERE tipo_movimiento = 'INGRESO' {date_filter} {search_filter}
        GROUP BY hora, i.departamento
        ORDER BY hora;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/duration-hourly-departamento")
def get_duration_hourly_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e1.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
            
        query = f"""
        WITH durations AS (
            SELECT 
                e1.person_id,
                i.departamento,
                EXTRACT(HOUR FROM e1.timestamp) as hora_ingreso,
                EXTRACT(EPOCH FROM (e2.timestamp - e1.timestamp))/3600 as horas
            FROM eventos e1
            JOIN eventos e2 ON e1.person_id = e2.person_id 
                AND e2.timestamp > e1.timestamp 
                AND e2.timestamp - e1.timestamp < interval '14 hours'
            JOIN integrantes i ON e1.person_id = i.id
            WHERE e1.tipo_movimiento = 'INGRESO' 
              AND e2.tipo_movimiento = 'SALIDA'
              {date_filter} {search_filter}
        )
        SELECT 
            hora_ingreso as hora,
            departamento,
            AVG(horas) as value
        FROM durations
        GROUP BY hora, departamento
        ORDER BY hora;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/hourly")
def get_hourly_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        
        query = f"""
        SELECT 
            EXTRACT(HOUR FROM timestamp) as h,
            COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos,
            COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas
        FROM ({base_query}) as d
        GROUP BY h
        ORDER BY h;
        """
        cur.execute(query, params)
        res = cur.fetchall()
        
        data = []
        counts = {int(r['h']): r for r in res}
        for i in range(24):
            if i in counts:
                data.append({"hora": f"{i:02d}:00", "ingresos": counts[i]['ingresos'], "salidas": counts[i]['salidas']})
            else:
                data.append({"hora": f"{i:02d}:00", "ingresos": 0, "salidas": 0})
        return data
    finally:
        cur.close(); conn.close()

@router.get("/charts/lane")
def get_lane_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT carril as name, COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos, COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas FROM ({base_query}) as d WHERE carril != 'Desconocido' GROUP BY carril;", params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/pie")
def get_pie_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT COUNT(*) FILTER (WHERE tipo_movimiento = 'INGRESO') as ingresos, COUNT(*) FILTER (WHERE tipo_movimiento = 'SALIDA') as salidas FROM ({base_query}) as d", params)
        res = cur.fetchone()
        return [
            {"name": "Ingresos", "value": res['ingresos'] or 0},
            {"name": "Salidas", "value": res['salidas'] or 0}
        ]
    finally:
        cur.close(); conn.close()

@router.get("/charts/heatmap")
def get_heatmap_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT timestamp::date::text as fecha, EXTRACT(HOUR FROM timestamp) as hora, COUNT(*) as value FROM ({base_query}) as d GROUP BY fecha, hora ORDER BY fecha DESC, hora LIMIT 500;", params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/departamento")
def get_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"""
            SELECT i.departamento as name, COUNT(*) as value 
            FROM ({base_query}) as d 
            JOIN integrantes i ON d.person_id = i.id 
            WHERE i.departamento IS NOT NULL AND i.departamento != ''
            GROUP BY i.departamento 
            ORDER BY value DESC;
        """, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/duration")
def get_duration_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
        
        query = f"""
        WITH daily_trips AS (
            SELECT 
                e.person_id, 
                e.timestamp::date as fecha,
                MIN(e.timestamp) as start_time,
                MAX(e.timestamp) as end_time
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
            GROUP BY e.person_id, fecha
            HAVING MIN(e.timestamp) != MAX(e.timestamp)
        )
        SELECT 
            EXTRACT(HOUR FROM start_time) as hora,
            AVG(EXTRACT(EPOCH FROM (end_time - start_time))/3600) as avg_hours
        FROM daily_trips
        GROUP BY hora
        ORDER BY hora;
        """
        cur.execute(query, params); results = cur.fetchall()
        
        full_duration = []
        res_map = {int(r['hora']): r for r in results}
        for h in range(24):
            if h in res_map:
                full_duration.append({
                    "hora": f"{h:02d}:00", 
                    "horas": round(float(res_map[h]['avg_hours']), 2)
                })
            else:
                full_duration.append({"hora": f"{h:02d}:00", "horas": 0})
        return full_duration
    finally:
        cur.close(); conn.close()

@router.get("/charts/duration-departamento")
def get_duration_departamento_chart(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND e.timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)
        
        query = f"""
        WITH user_daily_duration AS (
            SELECT 
                e.person_id, 
                e.timestamp::date as fecha,
                i.departamento,
                EXTRACT(EPOCH FROM (MAX(e.timestamp) - MIN(e.timestamp)))/3600 as hours
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
            GROUP BY e.person_id, fecha, i.departamento
            HAVING COUNT(*) > 1
        )
        SELECT 
            departamento as name,
            AVG(hours) as value
        FROM user_daily_duration
        GROUP BY departamento
        ORDER BY value DESC;
        """
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close(); conn.close()

@router.get("/charts/summary-stats")
def get_summary_stats(fecha: Optional[str] = None, search: Optional[str] = None, current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        date_filter = "AND timestamp::date = %s" if fecha else ""
        params = []
        if fecha: params.append(fecha)
        search_filter = get_search_filter(search, params)

        base_query = f"""
        WITH deduplicated AS (
            SELECT e.*, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, e.id) as prev_ts
            FROM eventos e
            JOIN integrantes i ON e.person_id = i.id
            WHERE 1=1 {date_filter} {search_filter}
        )
        SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
        """
        cur.execute(f"SELECT EXTRACT(HOUR FROM timestamp) as hora, COUNT(*) as count FROM ({base_query}) as d GROUP BY hora ORDER BY count DESC LIMIT 1", params)
        peak = cur.fetchone()
        
        cur.execute(f"SELECT COUNT(DISTINCT person_id) as count FROM ({base_query}) as d", params)
        users = cur.fetchone()

        return {
            "peak_hour": f"{int(peak['hora'] or 0):02d}:00" if peak else "N/A",
            "unique_users": users['count'] if users else 0
        }
    finally:
        cur.close(); conn.close()

@router.get("/charts/sequence")
def get_sequence_chart(current_user: str = Depends(get_current_user)):
    conn = get_db_connection(); cur = conn.cursor(cursor_factory=RealDictCursor)
    try:
        cur.execute("SELECT person_id, count(*) as count FROM eventos GROUP BY person_id ORDER BY count DESC LIMIT 10;")
        top_uids = cur.fetchall(); sequences = []
        for row in top_uids:
            uid = row['person_id']
            cur.execute("SELECT nombre, apellido FROM integrantes WHERE id = %s", (uid,))
            user = cur.fetchone()
            base_query = """
            WITH deduplicated AS (
                SELECT *, LAG(timestamp) OVER (PARTITION BY person_id, tipo_movimiento ORDER BY timestamp, id) as prev_ts
                FROM eventos WHERE person_id = %s
            )
            SELECT * FROM deduplicated WHERE prev_ts IS NULL OR timestamp - prev_ts > interval '5 minutes'
            """
            cur.execute(f"SELECT timestamp::text as t, CASE WHEN tipo_movimiento = 'INGRESO' THEN 1 ELSE -1 END as tipo, tipo_movimiento as label FROM ({base_query}) as d ORDER BY timestamp ASC, id ASC LIMIT 50;", (uid,))
            evts = cur.fetchall()
            sequences.append({"id": uid, "nombre": f"{user['nombre']} {user['apellido']}", "eventos": evts})
        return sequences
    finally:
        cur.close(); conn.close()
