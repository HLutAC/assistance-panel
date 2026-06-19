import React, { useRef, useState, useEffect } from 'react';
import { 
  FileText, Download, Table as TableIcon, Calendar, Clock, 
  Users, Building2, Search, X, User, ShieldCheck, 
  Activity, ArrowRight, Fingerprint
} from 'lucide-react';
import * as XLSX from 'xlsx';




interface ReportViewProps {
  summary: any;
  charts: any;
  selectedDate: string;
  token: string | null;
}


const ReportView: React.FC<ReportViewProps> = ({ summary, charts, selectedDate, token }) => {

  const [isGenerating, setIsGenerating] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);


  const [searchId, setSearchId] = useState('');
  const [individualData, setIndividualData] = useState<any>(null);
  const [globalEvents, setGlobalEvents] = useState<any[]>([]);
  const [loadingStudent, setLoadingStudent] = useState(false);
  const [loadingGlobal, setLoadingGlobal] = useState(false);

  const [dailySummary, setDailySummary] = useState<any>(null);

  // Fetch Global Events for the audit log
  useEffect(() => {
    const fetchGlobalEvents = async () => {
      setLoadingGlobal(true);
      try {
        const params = new URLSearchParams();
        if (selectedDate) params.append('fecha', selectedDate);
        const res = await fetch(`http://${window.location.hostname}:8000/api/reports/global-events?${params.toString()}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        });

        const data = await res.json();
        setGlobalEvents(data);
        
        // If no date is selected, fetch "Today" summary for the KPI part of the report
        if (!selectedDate) {
          const today = new Date().toISOString().split('T')[0];
          const sumRes = await fetch(`http://${window.location.hostname}:8000/api/summary?fecha=${today}`, {
            headers: { 'Authorization': `Bearer ${token}` }
          });

          const sumData = await sumRes.json();
          setDailySummary(sumData);
        } else {
          setDailySummary(null);
        }
      } catch (e) {
        console.error("Global Events Load Fail:", e);
      } finally {
        setLoadingGlobal(false);
      }
    };
    fetchGlobalEvents();
  }, [selectedDate, token]);

  // Actualizar previsualización PDF cuando cambian los datos (Desde Backend)
  useEffect(() => {
    let currentUrl: string | null = null;
    
    const updatePreview = async () => {
      if (!token) return;
      try {
        const response = await fetch(`http://${window.location.hostname}:8000/api/reports/pdf`, {
          method: 'POST',
          headers: { 
            'Authorization': `Bearer ${token}`,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            data_type: individualData ? 'individual' : 'global',
            summary: dailySummary || summary,
            charts: charts,
            selected_date: selectedDate,
            individual_data: individualData,
            global_events: globalEvents
          })
        });

        if (!response.ok) throw new Error("Backend PDF fail");
        
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        currentUrl = url;
        setPreviewUrl(url);
      } catch (e) {
        console.error("Preview Fetch Error:", e);
      }
    };
    
    const timer = setTimeout(updatePreview, 800);
    
    return () => {
      clearTimeout(timer);
      if (currentUrl) URL.revokeObjectURL(currentUrl);
    };
  }, [summary, charts, selectedDate, individualData, globalEvents, dailySummary, token]);




  const handleSearchStudent = async () => {
    if (!searchId.trim()) return;
    setLoadingStudent(true);
    setErrorMsg(null);
    try {
      const params = new URLSearchParams({ person_id: searchId });
      if (selectedDate) params.append('fecha', selectedDate);
      
        const res = await fetch(`http://${window.location.hostname}:8000/api/reports/individual?${params.toString()}`, {
          headers: { 'Authorization': `Bearer ${token}` }
        });

      const data = await res.json();
      
      if (data.error) {
        setErrorMsg("Persona no encontrada o sin registros en el periodo.");
        setIndividualData(null);
      } else {
        setIndividualData(data);
      }
    } catch (e) {
      setErrorMsg("Error de conexión con el servidor de auditoría.");
    } finally {
      setLoadingStudent(false);
    }
  };

  const exportPDF = () => {
    if (!previewUrl) return;
    // Simplemente descargar el blob que ya tenemos en la previsualización
    const link = document.createElement('a');
    link.href = previewUrl;
    link.download = `Auditoria_${individualData ? 'Individual' : 'Global'}_${selectedDate || 'Full'}.pdf`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };







  const exportExcel = () => {
    const wsData = [
      ["REPORTE DE AUDITORÍA - CONTROL V5.0"],
      ["FECHA REPORTE", selectedDate || "HISTÓRICO COMPLETO"],
      ["EMITIDO EL", new Date().toLocaleString()],
      [],
      individualData ? ["FICHA DE AUDITORÍA INDIVIDUAL"] : ["RESUMEN GLOBAL DEL SISTEMA"],
      individualData ? ["Nombre", `${individualData.person.nombre} ${individualData.person.apellido}`] : ["Total Ingresos", summary?.ingresos || 0],
      individualData ? ["ID", individualData.person.id] : ["Total Salidas", summary?.salidas || 0],
      [],
      ["LOG DE ACTIVIDAD DETALLADO"],
      ["Timestamp", "ID", "Nombre", "Movimiento", "Carril"]
    ];

    const logs = individualData ? individualData.events : globalEvents;
    logs.forEach((e: any) => {
      wsData.push([
        e.t, 
        e.person_id, 
        e.nombre ? `${e.nombre} ${e.apellido}` : (individualData ? `${individualData.person.nombre} ${individualData.person.apellido}` : '---'),
        e.tipo_movimiento,
        e.carril
      ]);
    });

    const ws = XLSX.utils.aoa_to_sheet(wsData);
    const wb = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(wb, ws, "Audit_Log");
    XLSX.writeFile(wb, `Audit_${individualData ? 'Ind_' + searchId : 'Global'}_${selectedDate || 'Full'}.xlsx`);
  };

  return (
    <div className="space-y-6 animate-in fade-in duration-500 pb-20">
      {/* Control Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        <div className="lg:col-span-8 bg-white p-6 rounded-lg border border-slate-200 shadow-sm flex flex-col md:flex-row gap-6 items-center">
          <div className="flex-1 w-full">
            <div className="flex items-center gap-3 mb-4">
              <ShieldCheck className="text-blue-600" size={22} />
              <div>
                <h2 className="text-lg font-black text-slate-800 tracking-tight">Motor de Reportes</h2>
                <p className="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Generador de documentación</p>
              </div>
            </div>
            
            <div className="relative group">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input 
                type="text"
                placeholder="Ingresar ID para Ficha Individual..."
                value={searchId}
                onChange={(e) => setSearchId(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearchStudent()}
                className="w-full pl-12 pr-24 py-3.5 bg-slate-50 border border-slate-200 rounded-md text-sm font-bold focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600 transition-all text-slate-800"
              />
              <button 
                onClick={handleSearchStudent}
                disabled={loadingStudent}
                className="absolute right-2 top-1/2 -translate-y-1/2 px-4 py-2 bg-blue-600 text-white rounded-md text-[10px] font-black uppercase hover:bg-blue-700 transition-all shadow-sm disabled:opacity-50"
              >
                {loadingStudent ? '...' : 'Buscar'}
              </button>
            </div>
          </div>

          <div className="flex gap-3 shrink-0">
            <button onClick={exportExcel} className="p-3.5 bg-emerald-50 text-emerald-700 rounded-md border border-emerald-200 hover:bg-emerald-100 transition-all active:scale-95" title="Exportar Excel">
              <TableIcon size={18} />
            </button>
            <button 
              onClick={exportPDF} 
              disabled={isGenerating}
              className="flex items-center gap-3 px-6 py-3.5 bg-blue-600 text-white rounded-md font-bold text-xs uppercase tracking-wide hover:bg-blue-700 transition-all shadow-sm disabled:opacity-50"
            >
              {isGenerating ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div> : <Download size={16} />}
              {isGenerating ? 'Generando...' : 'Exportar PDF'}
            </button>
          </div>
        </div>

        <div className="lg:col-span-4 bg-blue-600 rounded-lg p-6 text-white shadow-sm relative overflow-hidden group">
          <Activity className="absolute -right-4 -bottom-4 w-28 h-28 text-white/10 group-hover:scale-110 transition-transform duration-700" />
          <div className="relative z-10">
            <div className="flex justify-between items-start mb-4">
              <span className="px-3 py-1 bg-white/20 rounded-full text-[9px] font-bold uppercase tracking-widest">Estado</span>
              {individualData ? (
                <button onClick={() => {setIndividualData(null); setSearchId('');}} className="p-1 hover:bg-white/20 rounded-lg transition-colors"><X size={14} /></button>
              ) : null}
            </div>
            <h3 className="text-xl font-black tracking-tight mb-1">
              {individualData ? 'Reporte Individual' : 'Reporte Global'}
            </h3>
            <p className="text-[10px] font-semibold text-blue-100 uppercase mb-4 opacity-80">
              {individualData ? `Ficha de ${individualData.person.nombre}` : 'Resumen estadístico del sistema'}
            </p>
            <div className="flex items-center gap-2 text-[11px] font-bold">
              <Calendar size={12} />
              <span>{selectedDate || 'Todo el Historial'}</span>
            </div>

            {individualData && (
              <button 
                onClick={() => {setIndividualData(null); setSearchId('');}}
                className="mt-4 w-full py-2.5 bg-white/10 hover:bg-white/20 border border-white/20 rounded-md text-[10px] font-bold uppercase tracking-widest transition-all flex items-center justify-center gap-2 group"
              >
                <ArrowRight size={14} className="rotate-180 group-hover:-translate-x-1 transition-transform" />
                Volver a Vista Global
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Error Banner */}
      {errorMsg && (
        <div className="bg-red-50 border border-red-100 p-4 rounded-md flex items-center gap-4 animate-in slide-in-from-top-4">
          <X className="text-red-500 cursor-pointer shrink-0" onClick={() => setErrorMsg(null)} />
          <p className="text-xs font-bold text-red-700 uppercase tracking-tight">{errorMsg}</p>
        </div>
      )}

      {/* PDF Preview */}
      <div className="flex justify-center p-6 bg-slate-100 rounded-lg border border-slate-200 relative" style={{ minHeight: '800px' }}>
        {previewUrl ? (
          <object 
            data={`${previewUrl}#toolbar=0&navpanes=0&scrollbar=0`}
            type="application/pdf"
            className="w-full max-w-[210mm] h-full rounded-md bg-white border border-slate-200 shadow-lg"
            style={{ minHeight: '780px' }}
          >
            <div className="flex flex-col items-center justify-center h-full text-slate-400 p-10 text-center">
              <FileText size={48} className="mb-4 opacity-20" />
              <p className="text-sm font-bold uppercase tracking-widest">Vista previa no disponible</p>
              <button onClick={exportPDF} className="mt-4 px-6 py-2 bg-blue-600 text-white rounded-md text-xs font-bold uppercase">Descargar para ver</button>
            </div>
          </object>
        ) : (
          <div className="flex items-center justify-center text-slate-500 font-bold uppercase tracking-widest text-sm">
            Generando vista previa...
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportView;
