from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from datetime import datetime
import io

# Configuración de Colores (Slate / Blue Theme)
COLORS = {
    'primary': colors.HexColor("#0f172a"),  # Slate 900
    'accent': colors.HexColor("#1d4ed8"),   # Blue 700
    'success': colors.HexColor("#059669"),  # Emerald 600
    'warning': colors.HexColor("#d97706"),  # Amber 600
    'text': colors.HexColor("#334155"),     # Slate 700
    'text_muted': colors.HexColor("#94a3b8"), # Slate 400
    'bg_light': colors.HexColor("#f8fafc"),  # Slate 50
    'border': colors.HexColor("#e2e8f0"),   # Slate 200
}

def generate_pdf_report(data_type, summary, charts, selected_date, individual_data=None, global_events=None):
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = 25 * mm

    def draw_footer():
        c.saveState()
        c.setStrokeColor(COLORS['border'])
        c.setLineWidth(0.5)
        c.line(margin, margin, width - margin, margin)
        
        c.setFont("Helvetica-Bold", 7)
        c.setFillColor(COLORS['text_muted'])
        c.drawString(margin, margin - 10, "ESTE DOCUMENTO ES CONFIDENCIAL Y PARA USO EXCLUSIVO.")
        
        c.drawRightString(width - margin, margin - 10, f"PÁGINA 1 DE 1")
        c.restoreState()

    def draw_header(title, subtitle):
        # University Name
        c.saveState()
        c.setFont("Helvetica-Bold", 14)
        c.setFillColor(COLORS['primary'])
        c.drawString(margin, height - 35*mm, "SISTEMA CENTRAL DE CONTROL DE ACCESOS")
        
        c.setFont("Helvetica", 8)
        c.setFillColor(COLORS['text_muted'])
        c.drawString(margin, height - 40*mm, "SISTEMA DE GESTIÓN DE ACCESOS")
        
        # Title Block
        c.setFont("Helvetica-Bold", 26)
        c.setFillColor(COLORS['primary'])
        c.drawString(margin, height - 58*mm, title)
        
        # Accent line
        c.setFillColor(COLORS['accent'])
        c.rect(margin, height - 64*mm, 15*mm, 1.2*mm, fill=1, stroke=0)
        
        c.setFont("Helvetica-Bold", 8)
        c.setFillColor(COLORS['accent'])
        c.drawString(margin + 18*mm, height - 63*mm, subtitle.upper())
        
        # Metadata Right
        c.setFont("Helvetica", 7)
        c.setFillColor(COLORS['text_muted'])
        c.drawRightString(width - margin, height - 35*mm, "FECHA EMISIÓN")
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica", 9)
        c.drawRightString(width - margin, height - 40*mm, datetime.now().strftime("%d/%m/%Y %H:%M"))
        
        c.setFont("Helvetica", 7)
        c.setFillColor(COLORS['text_muted'])
        c.drawRightString(width - margin, height - 48*mm, "RANGO DE CONSULTA")
        c.setFillColor(COLORS['accent'])
        c.setFont("Helvetica", 9)
        c.drawRightString(width - margin, height - 53*mm, selected_date or "HISTÓRICO_COMPLETO")
        
        # separator
        c.setStrokeColor(COLORS['border'])
        c.setLineWidth(0.2)
        c.line(margin, height - 65*mm, width - margin, height - 65*mm)
        c.restoreState()

    def draw_watermark():
        c.saveState()
        c.setFont("Helvetica-Bold", 60)
        c.setStrokeColor(colors.lightgrey)
        c.setFillColor(colors.lightgrey, alpha=0.05)
        c.translate(width/2, height/2)
        c.rotate(45)
        c.drawCentredString(0, 0, "AUDIT SYSTEM")
        c.restoreState()

    draw_watermark()

    if data_type == 'individual' and individual_data:
        draw_header("FICHA_AUDITORÍA", "Reporte Detallado de Usuario")
        p = individual_data['person']
        s = individual_data['stats']
        e = individual_data['events']
        
        # Profile Box
        box_y = height - 110*mm
        c.setFillColor(COLORS['bg_light'])
        c.roundRect(margin, box_y, width - 2*margin, 38*mm, 4*mm, stroke=0, fill=1)
        
        # Avatar Placeholder
        c.setFillColor(COLORS['accent'])
        c.roundRect(margin + 8*mm, box_y + 5*mm, 28*mm, 28*mm, 3*mm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 16)
        c.drawCentredString(margin + 22*mm, box_y + 16*mm, f"{p['nombre'][0]}{p['apellido'][0]}")
        
        # Profile Info
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 16)
        c.drawString(margin + 45*mm, box_y + 27*mm, f"{p['nombre']} {p['apellido']}".upper())
        
        c.setFont("Helvetica-Bold", 9)
        c.setFillColor(COLORS['accent'])
        c.drawString(margin + 45*mm, box_y + 21*mm, p['departamento'].upper())
        
        c.setFont("Helvetica", 7)
        c.setFillColor(COLORS['text_muted'])
        c.drawString(margin + 45*mm, box_y + 14*mm, "DNI / CÓDIGO:")
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica", 9)
        c.drawString(margin + 65*mm, box_y + 14*mm, p['id'])
        
        c.setFont("Helvetica", 7)
        c.setFillColor(COLORS['text_muted'])
        c.drawString(margin + 45*mm, box_y + 8*mm, "ESTADO:")
        c.setFillColor(COLORS['success'])
        c.setFont("Helvetica", 9)
        c.drawString(margin + 65*mm, box_y + 8*mm, "VERIFICADO / ACTIVO")
        
        # Stats Grid
        stats_y = height - 135*mm
        stat_w = (width - 2*margin) / 3
        stats = [
            ("INGRESOS", s['ingresos'], COLORS['success']),
            ("SALIDAS", s['salidas'], COLORS['warning']),
            ("TOTAL EVENTOS", s['ingresos'] + s['salidas'], COLORS['primary'])
        ]
        
        for i, (label, val, col) in enumerate(stats):
            sx = margin + (i * stat_w)
            c.setFillColor(COLORS['bg_light'])
            c.roundRect(sx, stats_y, stat_w - 5*mm, 20*mm, 3*mm, stroke=0, fill=1)
            
            c.setFont("Helvetica-Bold", 6)
            c.setFillColor(COLORS['text_muted'])
            c.drawString(sx + 5*mm, stats_y + 14*mm, label)
            
            c.setFont("Helvetica-Bold", 14)
            c.setFillColor(col)
            c.drawString(sx + 5*mm, stats_y + 6*mm, str(val))

        # Events Table
        table_y = height - 170*mm
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 9)
        c.drawString(margin, table_y, "CRONOLOGÍA DETALLADA DE MOVIMIENTOS")
        
        # Table Header
        header_y = table_y - 12*mm
        c.setFillColor(COLORS['primary'])
        c.rect(margin, header_y, width - 2*margin, 8*mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 7)
        c.drawString(margin + 5*mm, header_y + 3*mm, "MARCA DE TIEMPO (TIMESTAMP)")
        c.drawCentredString(width/2, header_y + 3*mm, "OPERACIÓN")
        c.drawRightString(width - margin - 5*mm, header_y + 3*mm, "PUNTO DE CONTROL / NODO")
        
        # Rows
        row_y = header_y - 8*mm
        for ev in e[:10]:
            c.setFillColor(COLORS['text'])
            c.setFont("Helvetica", 8)
            c.drawString(margin + 5*mm, row_y, ev['t'])
            
            is_ing = ev['tipo_movimiento'] == 'INGRESO'
            c.setFillColor(COLORS['success'] if is_ing else COLORS['warning'])
            c.setFont("Helvetica-Bold", 8)
            c.drawCentredString(width/2, row_y, ev['tipo_movimiento'])
            
            c.setFillColor(COLORS['text_muted'])
            c.setFont("Helvetica", 8)
            c.drawRightString(width - margin - 5*mm, row_y, f"CARRIL {ev['carril']}")
            
            c.setStrokeColor(COLORS['border'])
            c.setLineWidth(0.1)
            c.line(margin, row_y - 3*mm, width - margin, row_y - 3*mm)
            row_y -= 9*mm

    else:
        # Global Report
        draw_header("REPORTE_GERENCIAL", "Análisis Estadístico de Operaciones")
        
        # KPI Cards
        kpi_y = height - 100*mm
        kpi_w = (width - 2*margin) / 4
        kpis = [
            ("TOTAL INGRESOS", summary.get('ingresos', 0), COLORS['success']),
            ("TOTAL SALIDAS", summary.get('salidas', 0), COLORS['warning']),
            ("USUARIOS ÚNICOS", charts.get('summary', {}).get('unique_users', 0), COLORS['primary']),
            ("HORA PICO", charts.get('summary', {}).get('peak_hour', 'N/A'), COLORS['accent'])
        ]
        
        for i, (label, val, col) in enumerate(kpis):
            kx = margin + (i * kpi_w)
            c.setFillColor(COLORS['bg_light'])
            c.roundRect(kx, kpi_y, kpi_w - 4*mm, 28*mm, 4*mm, stroke=0, fill=1)
            
            c.setFont("Helvetica-Bold", 6)
            c.setFillColor(COLORS['text_muted'])
            c.drawString(kx + 4*mm, kpi_y + 20*mm, label)
            
            c.setFont("Helvetica-Bold", 18)
            c.setFillColor(col)
            c.drawString(kx + 4*mm, kpi_y + 8*mm, str(val))
            
            c.setFont("Helvetica", 6)
            c.setFillColor(COLORS['text_muted'])
            c.drawString(kx + 4*mm, kpi_y + 4*mm, "VERIFICADO POR SISTEMA")

        # Layout for Main Content
        content_y = kpi_y - 15*mm
        
        # --- BITÁCORA GLOBAL ---
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 9)
        c.drawString(margin, content_y, "BITÁCORA GLOBAL DE OPERACIONES")
        
        table_y = content_y - 8*mm
        c.setFillColor(COLORS['primary'])
        c.rect(margin, table_y, width - 2*margin, 6*mm, fill=1, stroke=0)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 6)
        c.drawString(margin + 5*mm, table_y + 2*mm, "PERSONA / ESTUDIANTE")
        c.drawRightString(width - margin - 5*mm, table_y + 2*mm, "HORA DE REGISTRO")
        
        row_y = table_y - 8*mm
        if global_events:
            for ev in global_events[:15]:
                c.setFillColor(COLORS['text'])
                c.setFont("Helvetica-Bold", 8)
                c.drawString(margin + 5*mm, row_y, f"{ev['nombre']} {ev['apellido']}".upper())
                
                c.setFont("Helvetica", 7)
                c.setFillColor(COLORS['text_muted'])
                c.drawRightString(width - margin - 5*mm, row_y, ev['t'].split(' ')[1])
                
                c.setStrokeColor(COLORS['border'])
                c.setLineWidth(0.1)
                c.line(margin, row_y - 2.5*mm, width - margin, row_y - 2.5*mm)
                row_y -= 8*mm

        draw_footer()
        c.showPage()
        
        # ==========================================
        # PAGE 2: ADVANCED ANALYTICS
        # ==========================================
        draw_header("ANÁLISIS ESTADÍSTICO", "Distribución y Tendencias Operativas")
        draw_watermark()
        
        col_w = (width - 2*margin - 10*mm) / 2
        content_y = height - 90*mm
        
        # --- LEFT: ACADEMIC DISTRIBUTION ---
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 9)
        c.drawString(margin, content_y, "DISTRIBUCIÓN POR FACULTAD")
        
        chart_y = content_y - 15*mm
        departamentos = charts.get('departamento', [])
        if departamentos:
            total_val = sum(e['value'] for e in departamentos) or 1
            for esc in departamentos[:15]:
                perc = (esc['value'] / total_val) * 100
                c.setFillColor(COLORS['text'])
                c.setFont("Helvetica-Bold", 7)
                c.drawString(margin, chart_y + 4*mm, esc['name'][:40].upper())
                c.drawRightString(margin + col_w, chart_y + 4*mm, f"{perc:.1f}%")
                c.setFillColor(COLORS['bg_light'])
                c.roundRect(margin, chart_y, col_w, 2*mm, 1*mm, stroke=0, fill=1)
                c.setFillColor(COLORS['accent'])
                c.roundRect(margin, chart_y, (perc/100)*col_w, 2*mm, 1*mm, stroke=0, fill=1)
                chart_y -= 10*mm

        # --- RIGHT: WEEKLY DISTRIBUTION ---
        right_col_x = margin + col_w + 10*mm
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 9)
        c.drawString(right_col_x, content_y, "ANÁLISIS DE CARGA SEMANAL")
        
        # Calculate weekly distribution
        days = ['Dom', 'Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab']
        counts = [0] * 7
        for d in (charts.get('heatmap') or []):
            try:
                if 'fecha' in d:
                    day_idx = datetime.strptime(d['fecha'], '%Y-%m-%d').weekday()
                    counts[(day_idx + 1) % 7] += d.get('value', 0)
            except: pass
        
        max_count = max(counts) or 1
        bar_area_y = content_y - 50*mm
        bar_w = (col_w - 10*mm) / 7
        
        for i, day in enumerate(days):
            bx = right_col_x + (i * bar_w)
            bar_h = (counts[i] / max_count) * 40*mm
            c.setFillColor(COLORS['accent'] if counts[i] == max_count else COLORS['bg_light'])
            c.rect(bx, bar_area_y, bar_w - 1*mm, bar_h, fill=1, stroke=0)
            c.setFillColor(COLORS['text_muted'])
            c.setFont("Helvetica-Bold", 6)
            c.drawCentredString(bx + (bar_w/2), bar_area_y - 4*mm, day)
        
        # --- RIGHT: DURATION RANGES ---
        duration_y = bar_area_y - 25*mm
        c.setFillColor(COLORS['primary'])
        c.setFont("Helvetica-Bold", 9)
        c.drawString(right_col_x, duration_y, "RANGOS DE PERMANENCIA")
        
        # Logic for duration boxes
        dur_y = duration_y - 12*mm
        dur_data = charts.get('duration', [])
        ranges = [("< 2H", 0, 2), ("2-5H", 2, 5), ("> 5H", 5, 24)]
        for label, low, high in ranges:
            count = 0
            if isinstance(dur_data, list):
                count = len([x for x in dur_data if isinstance(x, dict) and low <= x.get('value', 0) < high])
            
            c.setFillColor(COLORS['bg_light'])
            c.roundRect(right_col_x, dur_y, col_w, 8*mm, 2*mm, fill=1, stroke=0)
            c.setFillColor(COLORS['text'])
            c.setFont("Helvetica-Bold", 7)
            c.drawString(right_col_x + 3*mm, dur_y + 2.5*mm, label)
            c.drawRightString(right_col_x + col_w - 3*mm, dur_y + 2.5*mm, f"{count} USUARIOS")
            dur_y -= 10*mm

        draw_footer()
    c.showPage()
    c.save()
    
    buffer.seek(0)
    return buffer.getvalue()
