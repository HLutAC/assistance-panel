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
        setErrorMsg("Estudiante no encontrado o sin registros en el periodo.");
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
      ["REPORTE DE AUDITORÍA - SMARTACCESS V5.0"],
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
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        <div className="lg:col-span-8 bg-white/80 backdrop-blur-xl p-6 rounded-[32px] border border-white shadow-2xl shadow-blue-900/5 flex flex-col md:flex-row gap-6 items-center">
          <div className="flex-1 w-full">
            <div className="flex items-center gap-3 mb-4">
              <ShieldCheck className="text-blue-700" size={24} />
              <div>
                <h2 className="text-xl font-black text-slate-800 tracking-tight">Audit Engine V5.0</h2>
                <p className="text-[10px] font-black text-slate-400 uppercase tracking-widest">Generador de Documentación Forense</p>
              </div>
            </div>
            
            <div className="relative group">
              <Search className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <input 
                type="text"
                placeholder="Ingresar ID/DNI para Ficha Individual..."
                value={searchId}
                onChange={(e) => setSearchId(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearchStudent()}
                className="w-full pl-12 pr-24 py-4 bg-slate-50 border border-slate-100 rounded-2xl text-sm font-bold focus:outline-none focus:ring-2 focus:ring-blue-700/10 transition-all text-slate-800"
              />
              <button 
                onClick={handleSearchStudent}
                disabled={loadingStudent}
                className="absolute right-2 top-1/2 -translate-y-1/2 px-4 py-2 bg-blue-700 text-white rounded-xl text-[10px] font-black uppercase hover:bg-blue-800 transition-all shadow-lg shadow-blue-900/20 disabled:opacity-50"
              >
                {loadingStudent ? '...' : 'Auditar'}
              </button>
            </div>
          </div>

          <div className="flex gap-3 shrink-0">
            <button onClick={exportExcel} className="p-4 bg-emerald-50 text-emerald-700 rounded-2xl border border-emerald-100 hover:bg-emerald-100 transition-all active:scale-95">
              <TableIcon size={20} />
            </button>
            <button 
              onClick={exportPDF} 
              disabled={isGenerating}
              className="flex items-center gap-3 px-8 py-4 bg-slate-900 text-white rounded-2xl font-black text-xs uppercase tracking-widest hover:bg-slate-800 transition-all shadow-xl shadow-slate-900/20 disabled:opacity-50"
            >
              {isGenerating ? <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></div> : <Download size={18} />}
              {isGenerating ? 'Generando...' : 'Exportar Auditoría'}
            </button>
          </div>
        </div>

        <div className="lg:col-span-4 bg-blue-700 rounded-[32px] p-6 text-white shadow-xl shadow-blue-900/20 relative overflow-hidden group">
          <Activity className="absolute -right-4 -bottom-4 w-32 h-32 text-white/10 group-hover:scale-110 transition-transform duration-700" />
          <div className="relative z-10">
            <div className="flex justify-between items-start mb-6">
              <span className="px-3 py-1 bg-white/20 rounded-full text-[8px] font-black uppercase tracking-widest">Estado Auditoría</span>
              {individualData ? (
                <button onClick={() => {setIndividualData(null); setSearchId('');}} className="p-1 hover:bg-white/20 rounded-lg transition-colors"><X size={14} /></button>
              ) : null}
            </div>
            <h3 className="text-2xl font-black italic tracking-tighter mb-1">
              {individualData ? 'DETALLE_INDIVIDUAL' : 'REPORTE_SISTEMA'}
            </h3>
            <p className="text-[10px] font-bold text-blue-100 uppercase mb-4 opacity-80">
              {individualData ? `Ficha Técnica de ${individualData.person.nombre}` : 'Resumen Estadístico Global'}
            </p>
            <div className="flex items-center gap-2 text-[11px] font-black">
              <span>{selectedDate || 'Todo el Historial'}</span>
              <ArrowRight size={12} />
              <span className="text-blue-200">ID_NODE_01</span>
            </div>

            {individualData && (
              <button 
                onClick={() => {setIndividualData(null); setSearchId('');}}
                className="mt-6 w-full py-3 bg-white/10 hover:bg-white/20 border border-white/20 rounded-2xl text-[10px] font-black uppercase tracking-widest transition-all flex items-center justify-center gap-2 group"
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
        <div className="bg-rose-50 border border-rose-100 p-4 rounded-2xl flex items-center gap-4 animate-in slide-in-from-top-4">
          <X className="text-rose-500 cursor-pointer" onClick={() => setErrorMsg(null)} />
          <p className="text-xs font-black text-rose-800 uppercase tracking-tight">{errorMsg}</p>
        </div>
      )}

      {/* Real PDF Preview Container */}
      <div className="flex justify-center p-8 bg-slate-900 rounded-[48px] border-4 border-slate-800 relative h-[800px]">
        {previewUrl ? (
          <object 
            data={`${previewUrl}#toolbar=0&navpanes=0&scrollbar=0`}
            type="application/pdf"
            className="w-full max-w-[210mm] h-full rounded-2xl bg-white border-0 shadow-2xl"
          >
            <div className="flex flex-col items-center justify-center h-full text-slate-400 p-10 text-center">
              <FileText size={48} className="mb-4 opacity-20" />
              <p className="text-sm font-black uppercase tracking-widest">Vista Previa no disponible</p>
              <button onClick={exportPDF} className="mt-4 px-6 py-2 bg-blue-700 text-white rounded-xl text-[10px] font-black uppercase">Descargar para ver</button>
            </div>
          </object>
        ) : (

          <div className="flex items-center justify-center text-slate-500 font-black uppercase tracking-[0.3em]">
            Generando Previsualización Técnica...
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportView;
