import React, { useState, useEffect, useRef } from 'react';
import { Upload, FileCheck, X, AlertCircle, RefreshCw, Wifi, WifiOff, Database, Clock, Copy, Check } from 'lucide-react';

const API_BASE = `http://${window.location.hostname}:8000/api`;

interface ImportViewProps {
  token: string | null;
}

interface Device {
  name: string;
  ip: string;
}

const ImportView: React.FC<ImportViewProps> = ({ token }) => {
  // CSV Import States
  const [dragActive, setDragActive] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [csvStatus, setCsvStatus] = useState<{ type: 'success' | 'error', msg: string } | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Hikvision ISAPI Sync States
  const [devices, setDevices] = useState<Device[]>([]);
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [loadingStatuses, setLoadingStatuses] = useState(false);
  const [syncingHik, setSyncingHik] = useState(false);
  const [selectedDuration, setSelectedDuration] = useState("1440");
  const [hikStatus, setHikStatus] = useState<{ type: 'success' | 'error', msg: string } | null>(null);

  // Raw Data Viewer States
  const [selectedRawDevice, setSelectedRawDevice] = useState("");
  const [selectedRawDuration, setSelectedRawDuration] = useState("60");
  const [rawJson, setRawJson] = useState<any | null>(null);
  const [loadingRaw, setLoadingRaw] = useState(false);
  const [rawError, setRawError] = useState<string | null>(null);
  const [copiedRaw, setCopiedRaw] = useState(false);
  const [rawViewMode, setRawViewMode] = useState<'table' | 'json'>('table');

  const handleCopyRaw = () => {
    if (!rawJson) return;
    navigator.clipboard.writeText(JSON.stringify(rawJson, null, 2));
    setCopiedRaw(true);
    setTimeout(() => setCopiedRaw(false), 2000);
  };

  const handleFetchRaw = async () => {
    if (!selectedRawDevice || !token) return;
    setLoadingRaw(true);
    setRawError(null);
    setRawJson(null);
    try {
      const res = await fetch(`${API_BASE}/hikvision/raw-events?ip=${selectedRawDevice}&duration_minutes=${selectedRawDuration}`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      const data = await res.json();
      if (res.ok) {
        setRawJson(data);
      } else {
        setRawError(data.detail || 'Error al consultar datos en crudo.');
      }
    } catch (err) {
      setRawError('Error de red al intentar conectar con el backend.');
    } finally {
      setLoadingRaw(false);
    }
  };

  const fetchDevicesAndStatuses = async () => {
    if (!token) return;
    setLoadingStatuses(true);
    try {
      const resConfig = await fetch(`${API_BASE}/config/devices`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (resConfig.ok) {
        const configData = await resConfig.json();
        const facialGroup = configData.find((g: any) => g.category === "Reconocimiento Facial");
        if (facialGroup) {
          const items = facialGroup.items || [];
          setDevices(items);
          if (items.length > 0) {
            setSelectedRawDevice(prev => prev || items[0].ip);
          }
        }
      }
      
      const resStatuses = await fetch(`${API_BASE}/devices/status`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      if (resStatuses.ok) {
        const statusData = await resStatuses.json();
        setStatuses(statusData);
      }
    } catch (err) {
      console.error("Error al obtener estado de dispositivos:", err);
    } finally {
      setLoadingStatuses(false);
    }
  };

  useEffect(() => {
    fetchDevicesAndStatuses();
  }, [token]);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragenter" || e.type === "dragover") setDragActive(true);
    else if (e.type === "dragleave") setDragActive(false);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      const droppedFile = e.dataTransfer.files[0];
      if (droppedFile.name.endsWith('.csv')) setFile(droppedFile);
      else setCsvStatus({ type: 'error', msg: 'Formato inválido. Se requiere un archivo .csv' });
    }
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) setFile(e.target.files[0]);
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setCsvStatus(null);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/upload`, { 
        method: 'POST', 
        headers: { 'Authorization': `Bearer ${token}` },
        body: formData 
      });

      const data = await res.json();
      if (res.ok) {
        setCsvStatus({ type: 'success', msg: `Sincronización completa: ${data.records || 0} registros procesados.` });
        setFile(null);
      } else {
        setCsvStatus({ type: 'error', msg: data.detail || 'Error en el procesamiento del archivo.' });
      }
    } catch (err) {
      setCsvStatus({ type: 'error', msg: 'Error de conexión con el motor de ingesta.' });
    } finally {
      setUploading(false);
    }
  };

  const handleHikvisionSync = async () => {
    setSyncingHik(true);
    setHikStatus(null);
    try {
      const res = await fetch(`${API_BASE}/hikvision/sync`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({ duration_minutes: parseInt(selectedDuration) })
      });
      const data = await res.json();
      if (res.ok && data.success) {
        setHikStatus({
          type: 'success',
          msg: `Sincronización ISAPI exitosa: ${data.devices_processed} dispositivos leídos, ${data.eventos_sincronizados} eventos nuevos.`
        });
        // Actualizar estados
        fetchDevicesAndStatuses();
      } else {
        setHikStatus({
          type: 'error',
          msg: data.detail || 'Error en la sincronización ISAPI con los terminales.'
        });
      }
    } catch (err) {
      setHikStatus({ type: 'error', msg: 'Error de red al intentar sincronizar terminales.' });
    } finally {
      setSyncingHik(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto space-y-10 animate-in fade-in slide-in-from-bottom-8 duration-700">
      <div className="text-center space-y-2">
        <span className="tech-label-light">Data Ingestion // Live Sync</span>
        <h2 className="text-4xl font-black text-slate-800 tracking-tight">Motor de Ingesta</h2>
        <p className="text-slate-500 text-sm max-w-lg mx-auto">
          Cargue archivos de transacciones CSV de forma manual o ejecute una sincronización directa mediante API ISAPI desde los terminales.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-10">
        
        {/* Left Card: CSV Upload */}
        <div className="polaris-glass p-8 relative overflow-hidden flex flex-col justify-between min-h-[480px]">
          <div>
            <div className="flex justify-between items-center mb-6">
              <span className="tech-label-light">Método 01 // CSV</span>
              <Database size={16} className="text-slate-400" />
            </div>
            <h3 className="text-xl font-black text-slate-800 mb-2">Carga Manual CSV</h3>
            <p className="text-xs text-slate-500 mb-6">Importe registros exportados de forma local en formato delimitado por comas.</p>
            
            <form 
              onDragEnter={handleDrag} 
              onDragOver={handleDrag} 
              onDragLeave={handleDrag} 
              onDrop={handleDrop}
              className={`relative border-2 border-dashed rounded-3xl p-8 transition-all duration-700 flex flex-col items-center justify-center space-y-6 ${
                dragActive ? 'border-blue-700 bg-blue-700/5' : 'border-slate-100 hover:border-slate-200 bg-white/30'
              }`}
            >
              <input ref={inputRef} type="file" className="hidden" accept=".csv" onChange={handleChange} />
              
              <div className="w-16 h-16 bg-white rounded-full flex items-center justify-center text-blue-700 shadow-lg border border-slate-50">
                {uploading ? (
                  <RefreshCw className="animate-spin" size={24} />
                ) : file ? (
                  <FileCheck size={24} className="text-emerald-500 animate-bounce" />
                ) : (
                  <Upload size={24} />
                )}
              </div>

              <div className="text-center">
                {file ? (
                  <div className="space-y-4">
                    <p className="text-sm font-black text-slate-800 break-all">{file.name}</p>
                    <div className="flex items-center justify-center gap-3">
                      <button type="button" onClick={() => setFile(null)} className="p-2 text-slate-400 hover:text-rose-500 transition-colors">
                        <X size={16} />
                      </button>
                      <button 
                        type="button"
                        onClick={handleUpload}
                        disabled={uploading}
                        className="px-6 py-2 bg-blue-700 text-white font-black text-[10px] uppercase tracking-[0.2em] rounded-xl hover:bg-blue-800 transition-all shadow-md active:scale-95 disabled:opacity-50"
                      >
                        {uploading ? 'PROCESANDO...' : 'PROCESAR CSV'}
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-4">
                    <p className="text-sm font-black text-slate-600">Arrastre su archivo .CSV aquí</p>
                    <button 
                      type="button"
                      onClick={() => inputRef.current?.click()}
                      className="px-6 py-2 bg-white border border-slate-200 text-slate-500 font-bold text-[10px] uppercase tracking-widest rounded-xl hover:bg-slate-50 transition-all shadow-sm"
                    >
                      Explorar
                    </button>
                  </div>
                )}
              </div>
            </form>
          </div>

          {csvStatus && (
            <div className={`mt-6 p-4 rounded-xl flex items-center gap-3 border animate-in zoom-in-95 duration-500 ${
              csvStatus.type === 'success' ? 'bg-emerald-50 border-emerald-100 text-emerald-700' : 'bg-rose-50 border-rose-100 text-rose-700'
            }`}>
              {csvStatus.type === 'success' ? <FileCheck size={16} /> : <AlertCircle size={16} />}
              <span className="text-[10px] font-black uppercase tracking-tight">{csvStatus.msg}</span>
            </div>
          )}
        </div>

        {/* Right Column: Hikvision ISAPI Direct Sync */}
        <div className="polaris-glass p-8 relative overflow-hidden flex flex-col justify-between min-h-[480px]">
          <div>
            <div className="flex justify-between items-center mb-6">
              <span className="tech-label-light">Método 02 // Live</span>
              <Clock size={16} className="text-slate-400" />
            </div>
            <h3 className="text-xl font-black text-slate-800 mb-2">Conexión Directa ISAPI</h3>
            <p className="text-xs text-slate-500 mb-6">Sincronice eventos en tiempo real desde terminales DS-K5671-ZU.</p>

            <div className="space-y-6">
              <div className="flex flex-col space-y-2">
                <label className="text-[10px] font-black uppercase text-slate-400 tracking-wider">Ventana de Tiempo</label>
                <div className="flex gap-3">
                  <select 
                    value={selectedDuration}
                    onChange={(e) => setSelectedDuration(e.target.value)}
                    className="flex-1 bg-white border border-slate-200 rounded-xl px-4 py-2 text-xs font-bold text-slate-600 focus:outline-none focus:border-blue-700 transition-all shadow-sm"
                  >
                    <option value="60">Última Hora</option>
                    <option value="360">Últimas 6 Horas</option>
                    <option value="1440">Últimas 24 Horas</option>
                    <option value="10080">Últimos 7 Días</option>
                  </select>

                  <button
                    type="button"
                    onClick={handleHikvisionSync}
                    disabled={syncingHik}
                    className="px-6 py-2.5 bg-slate-900 text-white font-black text-[10px] uppercase tracking-[0.2em] rounded-xl hover:bg-black transition-all shadow-md active:scale-95 disabled:opacity-50 flex items-center gap-2"
                  >
                    {syncingHik ? (
                      <>
                        <RefreshCw className="animate-spin" size={12} />
                        Sincronizando...
                      </>
                    ) : (
                      'Sincronizar'
                    )}
                  </button>
                </div>
              </div>

              <div className="space-y-3">
                <div className="flex justify-between items-center">
                  <label className="text-[10px] font-black uppercase text-slate-400 tracking-wider">Terminales Configurados</label>
                  <button 
                    type="button" 
                    onClick={fetchDevicesAndStatuses}
                    disabled={loadingStatuses}
                    className="p-1 text-slate-400 hover:text-slate-600 transition-colors"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${loadingStatuses ? 'animate-spin' : ''}`} />
                  </button>
                </div>

                <div className="bg-slate-50/50 rounded-2xl p-4 border border-slate-100 max-h-36 overflow-y-auto space-y-3">
                  {devices.length === 0 ? (
                    <div className="text-center py-4 text-slate-400 text-xs">No hay terminales configurados.</div>
                  ) : (
                    devices.map((dev) => {
                      const status = statuses[dev.ip] || "offline";
                      const isOnline = status === "online";
                      return (
                        <div key={dev.ip} className="flex justify-between items-center border-b border-slate-100/50 pb-2 last:border-0 last:pb-0">
                          <div>
                            <div className="text-[11px] font-black text-slate-700 uppercase tracking-tight">{dev.name}</div>
                            <div className="text-[10px] text-slate-400 font-mono">{dev.ip}</div>
                          </div>
                          <div className={`flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[9px] font-black uppercase tracking-wider ${
                            isOnline ? 'bg-emerald-50 text-emerald-600' : 'bg-slate-150 text-slate-400'
                          }`}>
                            {isOnline ? <Wifi size={10} /> : <WifiOff size={10} />}
                            {isOnline ? 'Online' : 'Offline'}
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          </div>

          {hikStatus && (
            <div className={`mt-6 p-4 rounded-xl flex items-center gap-3 border animate-in zoom-in-95 duration-500 ${
              hikStatus.type === 'success' ? 'bg-emerald-50 border-emerald-100 text-emerald-700' : 'bg-rose-50 border-rose-100 text-rose-700'
            }`}>
              {hikStatus.type === 'success' ? <FileCheck size={16} /> : <AlertCircle size={16} />}
              <span className="text-[10px] font-black uppercase tracking-tight">{hikStatus.msg}</span>
            </div>
          )}
        </div>

      </div>

      {/* Raw Data Viewer (Temporary) */}
      <div className="polaris-glass p-8 space-y-6">
        <div className="flex justify-between items-center">
          <div>
            <span className="tech-label-light">Debug // Raw ISAPI</span>
            <h3 className="text-xl font-black text-slate-800">Visor de Datos en Crudo (Temporal)</h3>
          </div>
          <span className="text-[9px] font-black uppercase text-rose-500 bg-rose-50 px-2 py-0.5 rounded">MODO DESARROLLADOR</span>
        </div>
        
        <div className="flex flex-wrap gap-4 items-end">
          <div className="flex-1 min-w-[200px] space-y-2">
            <label className="text-[10px] font-black uppercase text-slate-400 tracking-wider">Dispositivo</label>
            <select 
              value={selectedRawDevice}
              onChange={(e) => setSelectedRawDevice(e.target.value)}
              className="w-full bg-white border border-slate-200 rounded-xl px-4 py-2 text-xs font-bold text-slate-600 focus:outline-none focus:border-blue-700 transition-all shadow-sm"
            >
              <option value="">Seleccione un dispositivo...</option>
              {devices.map(d => (
                <option key={d.ip} value={d.ip}>{d.name} ({d.ip})</option>
              ))}
            </select>
          </div>

          <div className="w-44 space-y-2">
            <label className="text-[10px] font-black uppercase text-slate-400 tracking-wider">Ventana de Tiempo</label>
            <select 
              value={selectedRawDuration}
              onChange={(e) => setSelectedRawDuration(e.target.value)}
              className="w-full bg-white border border-slate-200 rounded-xl px-4 py-2 text-xs font-bold text-slate-600 focus:outline-none focus:border-blue-700 transition-all shadow-sm"
            >
              <option value="15">Últimos 15 min</option>
              <option value="60">Última Hora</option>
              <option value="180">Últimas 3 Horas</option>
              <option value="360">Últimas 6 Horas</option>
              <option value="720">Últimas 12 Horas</option>
              <option value="1440">Últimas 24 Horas</option>
              <option value="4320">Últimos 3 Días</option>
              <option value="10080">Últimos 7 Días</option>
              <option value="20160">Últimos 14 Días</option>
              <option value="43200">Últimos 30 Días</option>
            </select>
          </div>

          <button
            type="button"
            onClick={handleFetchRaw}
            disabled={loadingRaw || !selectedRawDevice}
            className="px-6 py-2.5 bg-blue-700 text-white font-black text-[10px] uppercase tracking-[0.2em] rounded-xl hover:bg-blue-800 transition-all shadow-md active:scale-95 disabled:opacity-50 flex items-center gap-2"
          >
            {loadingRaw ? <RefreshCw className="animate-spin" size={12} /> : null}
            {loadingRaw ? 'Consultando...' : 'Consultar Datos'}
          </button>
        </div>

        {rawError && (
          <div className="p-4 bg-rose-50 border border-rose-100 text-rose-700 rounded-xl text-xs font-bold uppercase">
            {rawError}
          </div>
        )}

        {rawJson && (
          <div className="space-y-4">
            {/* Stats counters */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                <div className="text-[9px] font-black text-slate-400 uppercase">Dispositivo</div>
                <div className="text-sm font-black text-slate-700 mt-1">{rawJson.device}</div>
                <div className="text-[9px] font-mono text-slate-400">{rawJson.ip} — Carril {rawJson.carril} — {rawJson.tipo_movimiento}</div>
              </div>
              <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
                <div className="text-[9px] font-black text-slate-400 uppercase">Eventos Crudos</div>
                <div className="text-2xl font-black text-slate-700 mt-1">{rawJson.total_crudo}</div>
              </div>
              <div className="bg-rose-50 rounded-xl p-4 border border-rose-100">
                <div className="text-[9px] font-black text-rose-400 uppercase">Descartados</div>
                <div className="text-2xl font-black text-rose-600 mt-1">{rawJson.descartados_desconocido}</div>
                <div className="text-[9px] text-rose-400">Desconocidos + Dedup 5min</div>
              </div>
              <div className="bg-emerald-50 rounded-xl p-4 border border-emerald-100">
                <div className="text-[9px] font-black text-emerald-500 uppercase">Eventos Limpios</div>
                <div className="text-2xl font-black text-emerald-700 mt-1">{rawJson.total_limpio}</div>
              </div>
            </div>

            <div className="text-[9px] font-mono font-bold text-slate-400 uppercase px-1">
              Rango consultado: {rawJson.rango}
            </div>

            {/* Header controls */}
            <div className="flex justify-between items-center bg-slate-950 px-6 py-3 rounded-t-2xl border border-slate-900 text-[10px] font-black text-slate-400">
              <span className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
                {rawJson.total_limpio} REGISTROS LIMPIOS — ESTRUCTURA DB
              </span>
              <div className="flex items-center gap-3">
                <div className="flex bg-slate-905 rounded-lg p-0.5 border border-slate-800">
                  <button
                    onClick={() => setRawViewMode('table')}
                    className={`px-3 py-1 rounded-md text-[9px] font-black uppercase transition-all ${
                      rawViewMode === 'table' ? 'bg-blue-700 text-white' : 'hover:text-white'
                    }`}
                  >
                    Tabla
                  </button>
                  <button
                    onClick={() => setRawViewMode('json')}
                    className={`px-3 py-1 rounded-md text-[9px] font-black uppercase transition-all ${
                      rawViewMode === 'json' ? 'bg-blue-700 text-white' : 'hover:text-white'
                    }`}
                  >
                    JSON
                  </button>
                </div>
                <button
                  onClick={handleCopyRaw}
                  className="flex items-center gap-1.5 px-3 py-1 bg-slate-900 border border-slate-800 rounded-lg hover:bg-slate-850 hover:text-white transition-colors uppercase font-black"
                >
                  {copiedRaw ? <Check size={10} className="text-emerald-500" /> : <Copy size={10} />}
                  {copiedRaw ? 'COPIADO' : 'COPIAR JSON'}
                </button>
              </div>
            </div>

            {rawViewMode === 'table' ? (
              <div className="border border-slate-200 rounded-b-2xl overflow-hidden bg-white shadow-sm">
                <div className="overflow-x-auto max-h-[500px] custom-scrollbar">
                  <table className="w-full text-left border-collapse">
                    <thead className="sticky top-0 z-10">
                      <tr className="bg-slate-50 border-b border-slate-200">
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">person_id</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">nombre</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">apellido</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">departamento</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">timestamp</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">tipo_mov</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">carril</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">source</th>
                        <th className="p-3 text-[10px] font-black text-slate-400 uppercase tracking-wider">foto</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 text-xs font-bold text-slate-600">
                      {(rawJson.eventos || []).length === 0 ? (
                        <tr>
                          <td colSpan={9} className="p-8 text-center text-slate-400">
                            No se encontraron eventos limpios en este periodo.
                          </td>
                        </tr>
                      ) : (
                        (rawJson.eventos || []).map((ev: any, idx: number) => (
                          <tr key={idx} className="hover:bg-slate-50/50 transition-colors">
                            <td className="p-3 font-mono text-slate-700">{ev.person_id}</td>
                            <td className="p-3 uppercase">{ev.nombre}</td>
                            <td className="p-3 uppercase">{ev.apellido}</td>
                            <td className="p-3 text-[10px] text-slate-500 max-w-[150px] truncate" title={ev.departamento}>{ev.departamento}</td>
                            <td className="p-3 font-mono text-[10px] text-slate-500 whitespace-nowrap">{ev.timestamp}</td>
                            <td className="p-3">
                              <span className={`px-2 py-0.5 rounded text-[9px] font-black uppercase ${
                                ev.tipo_movimiento === 'INGRESO' ? 'bg-emerald-50 text-emerald-600' : 'bg-amber-50 text-amber-600'
                              }`}>
                                {ev.tipo_movimiento}
                              </span>
                            </td>
                            <td className="p-3 font-mono text-slate-500">{ev.carril}</td>
                            <td className="p-3 text-[10px] font-mono text-slate-400 whitespace-nowrap">{ev.source_file}</td>
                            <td className="p-3">
                              {ev.picture_url ? (
                                <a 
                                  href={`http://${window.location.hostname}:8000/api/hikvision/picture?ip=${ev.ip || selectedRawDevice}&url=${encodeURIComponent(ev.picture_url)}&token=${token}`} 
                                  target="_blank" 
                                  rel="noopener noreferrer" 
                                  className="text-blue-600 hover:underline text-[10px]"
                                >
                                  Ver Foto
                                </a>
                              ) : '-'}
                            </td>
                          </tr>
                        ))
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : (
              <pre className="bg-slate-950 text-emerald-400 p-6 rounded-b-2xl text-[10px] font-mono overflow-auto max-h-96 custom-scrollbar shadow-inner border border-slate-900 leading-relaxed">
                {JSON.stringify(rawJson, null, 2)}
              </pre>
            )}
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 pt-10">
        <div className="polaris-card p-8 space-y-4 opacity-60">
          <span className="tech-label-light">REQUISITOS</span>
          <h4 className="font-black text-slate-800 tracking-tight">Formato del Archivo</h4>
          <p className="text-[11px] text-slate-500 leading-relaxed font-bold uppercase tracking-wide">
            EL CSV DEBE CONTENER COLUMNAS ESTÁNDAR: ID, NOMBRE, APELLIDO, ESCUELA. CARACTERES ESPECIALES SERÁN NORMALIZADOS DURANTE LA INGESTA_
          </p>
        </div>
        <div className="polaris-card p-8 space-y-4 opacity-60">
          <span className="tech-label-light">PROCESAMIENTO</span>
          <h4 className="font-black text-slate-800 tracking-tight">Capa de Seguridad</h4>
          <p className="text-[11px] text-slate-500 leading-relaxed font-bold uppercase tracking-wide">
            CADA REGISTRO ES VALIDADO PREVIAMENTE PARA EVITAR DUPLICADOS Y ASEGURAR LA INTEGRIDAD DE LA BASE DE DATOS CENTRALIZADA_
          </p>
        </div>
      </div>
    </div>
  );
};

export default ImportView;
