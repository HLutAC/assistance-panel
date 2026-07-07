import React, { useState, useEffect } from 'react';
import KPIStats from './components/KPIStats';
import DataTable from './components/DataTable';
import AnalyticsView from './components/AnalyticsView';
import ImportView from './components/ImportView';
import ConfigView from './components/ConfigView';
import EditView from './components/EditView';
import ReportView from './components/ReportView';
import LoginView from './components/LoginView';
import { LogOut, LayoutDashboard, ClipboardList, BarChart3, Database, Settings, Users, FileSignature, Menu, X } from 'lucide-react';


const API_BASE = `http://${window.location.hostname}:8000/api`;

const App: React.FC = () => {
  const [token, setToken] = useState<string | null>(localStorage.getItem('polaris_token'));
  const [user, setUser] = useState<any>(JSON.parse(localStorage.getItem('polaris_user') || 'null'));
  const [activeTab, setActiveTab] = useState('resumen');
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [isDesktopMenuOpen, setIsDesktopMenuOpen] = useState(true);

  const [summary, setSummary] = useState<any>(null);
  const [personas, setPersonas] = useState<any>([]);
  const [personasClean, setPersonasClean] = useState<any>([]);
  const [charts, setCharts] = useState<{
    hourly: any[];
    lane: any[];
    pie: any[];
    heatmap: any[];
    sequence: any[];
    departamento: any[];
    duration: any[];
    durationDepartamento: any[];
    hourlyDepartamento: any[];
    durationHourlyDepartamento: any[];
    summary: any;
  }>({
    hourly: [],
    lane: [],
    pie: [],
    heatmap: [],
    sequence: [],
    departamento: [],
    duration: [],
    durationDepartamento: [],
    hourlyDepartamento: [],
    durationHourlyDepartamento: [],
    summary: null
  });
  const [loading, setLoading] = useState(true);
  
  // Pagination, Search & Size State
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [searchTerm, setSearchTerm] = useState('');
  const [pageSize, setPageSize] = useState(50);
  const [departamento, setDepartamento] = useState('Todas');
  const [departamentos, setDepartamentos] = useState<string[]>([]);
  const [fecha, setFecha] = useState(new Date().toISOString().split('T')[0]);
  const [analyticsSearch, setAnalyticsSearch] = useState('');

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/config/departamentos`, { headers: { 'Authorization': `Bearer ${token}` } })
      .then(r => r.json())
      .then(setDepartamentos)
      .catch(console.error);
  }, [token]);


  const handleSearch = (term: string) => {
    setSearchTerm(term);
    setPage(1);
  };

  const handleSizeChange = (size: number) => {
    setPageSize(size);
    setPage(1);
  };

  useEffect(() => {
    const fetchData = async () => {
      if (!token) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const headers = { 'Authorization': `Bearer ${token}` };

        const today = new Date().toISOString().split('T')[0];
        // Only use 'today' for display purposes if needed, but let API handle empty fecha for global view
        const summaryDate = fecha;

        
        const queryParams = `page=${page}&size=${pageSize}${searchTerm ? `&search=${encodeURIComponent(searchTerm)}` : ''}${departamento !== 'Todas' ? `&departamento=${encodeURIComponent(departamento)}` : ''}&fecha=${fecha || ''}`;
        const analyticParams = new URLSearchParams({
          fecha: summaryDate,
          search: analyticsSearch
        }).toString();
        
        const responses = await Promise.all([
          fetch(`${API_BASE}/summary?fecha=${summaryDate}`, { headers }),
          fetch(`${API_BASE}/personas?${queryParams}`, { headers }),
          fetch(`${API_BASE}/personas?${queryParams}&clean=true`, { headers }),
          fetch(`${API_BASE}/charts/hourly?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/lane?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/pie?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/heatmap?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/sequence`, { headers }),
          fetch(`${API_BASE}/charts/departamento?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/summary-stats?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/duration?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/duration-departamento?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/hourly-departamento?${analyticParams}`, { headers }),
          fetch(`${API_BASE}/charts/duration-hourly-departamento?${analyticParams}`, { headers })
        ]);

        if (responses.some(r => r.status === 401)) {
          handleLogout();
          return;
        }

        const [
          summaryRes, 
          personasRes, 
          personasCleanRes, 
          hourlyRes, 
          laneRes, 
          pieRes, 
          heatmapRes, 
          sequenceRes, 
          departamentoRes, 
          summaryStatsRes,
          durationRes,
          durationDepartamentoRes,
          hourlyDepartamentoRes,
          durationHourlyDepartamentoRes
        ] = responses;



        const summaryData = await summaryRes.json();
        const personasData = await personasRes.json();
        const personasCleanData = await personasCleanRes.json();
        
        const hourlyData = await hourlyRes.json();
        const laneData = await laneRes.json();
        const pieData = await pieRes.json();
        const heatmapData = await heatmapRes.json();
        const sequenceData = await sequenceRes.json();
        const departamentoData = await departamentoRes.json();
        const summaryStats = await summaryStatsRes.json();
        const durationData = await durationRes.json();
        const durationDepartamentoData = await durationDepartamentoRes.json();
        const hourlyDepartamentoData = await hourlyDepartamentoRes.json();
        const durationHourlyDepartamentoData = await durationHourlyDepartamentoRes.json();

        setSummary(summaryData);
        setPersonas(personasData.items || []);
        setPersonasClean(personasCleanData.items || []);
        setTotal(personasData.total || 0);

        setCharts({ 
          hourly: Array.isArray(hourlyData) ? hourlyData : [],
          lane: Array.isArray(laneData) ? laneData : [],
          pie: Array.isArray(pieData) ? pieData : [],
          heatmap: Array.isArray(heatmapData) ? heatmapData : [],
          sequence: Array.isArray(sequenceData) ? sequenceData : [],
          departamento: Array.isArray(departamentoData) ? departamentoData : [],
          duration: Array.isArray(durationData) ? durationData : [],
          durationDepartamento: Array.isArray(durationDepartamentoData) ? durationDepartamentoData : [],
          hourlyDepartamento: Array.isArray(hourlyDepartamentoData) ? hourlyDepartamentoData : [],
          durationHourlyDepartamento: Array.isArray(durationHourlyDepartamentoData) ? durationHourlyDepartamentoData : [],
          summary: summaryStats || { peak_hour: 'N/A', unique_users: 0 }
        });

      } catch (error) {
        console.error("Error fetching data from API:", error);
      } finally {
        setLoading(false);
      }
    };

    fetchData();

    // Configurar auto-refresco cada 30 segundos para monitoreo en tiempo real
    const interval = setInterval(fetchData, 30000);
    return () => clearInterval(interval);
  }, [activeTab, page, searchTerm, pageSize, departamento, fecha, analyticsSearch, token]);

  const handleLogin = (newToken: string, newUser: any) => {
    localStorage.setItem('polaris_token', newToken);
    localStorage.setItem('polaris_user', JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  };

  const handleLogout = () => {
    localStorage.removeItem('polaris_token');
    localStorage.removeItem('polaris_user');
    setToken(null);
    setUser(null);
  };

  if (!token) {
    return <LoginView onLogin={handleLogin} />;
  }

  if (loading && !summary) {
    return (
      <div className="flex h-screen w-full bg-slate-50 overflow-hidden font-sans">
        {/* Skeleton Sidebar */}
        <div className="hidden md:flex flex-col w-64 h-full bg-white border-r border-slate-200">
          <div className="p-6 border-b border-slate-100 flex items-center gap-4">
            <div className="w-10 h-10 rounded-xl skeleton-shimmer"></div>
            <div className="flex-1 space-y-2">
              <div className="h-4 w-3/4 rounded-md skeleton-shimmer"></div>
              <div className="h-2 w-1/2 rounded-md skeleton-shimmer"></div>
            </div>
          </div>
          <div className="p-4 space-y-3">
            {[1, 2, 3, 4, 5, 6].map(i => (
              <div key={i} className="h-10 w-full rounded-xl skeleton-shimmer"></div>
            ))}
          </div>
        </div>

        {/* Skeleton Main Area */}
        <div className="flex-1 flex flex-col">
          <header className="h-16 md:h-20 bg-white border-b border-slate-200 px-8 flex items-center justify-between">
            <div className="h-6 w-48 rounded-md skeleton-shimmer"></div>
            <div className="h-8 w-32 rounded-lg skeleton-shimmer"></div>
          </header>
          <div className="flex-1 p-8">
            <div className="max-w-7xl mx-auto space-y-6">
              {/* Skeleton Cards */}
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {[1, 2, 3, 4].map(i => (
                  <div key={i} className="h-32 rounded-2xl bg-white border border-slate-200 skeleton-shimmer"></div>
                ))}
              </div>
              {/* Skeleton Table */}
              <div className="h-96 w-full rounded-2xl bg-white border border-slate-200 p-6 flex flex-col gap-4">
                <div className="h-10 w-full rounded-lg skeleton-shimmer"></div>
                <div className="flex-1 rounded-lg skeleton-shimmer"></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  // Placeholder Role logic: Database currently has no roles, defaulting to admin.
  // Add roles to DB table 'usuarios' to unlock granular features.
  const userRole = user?.rol || user?.role || 'admin';

  const NAVIGATION_TABS = [
    { id: 'resumen', label: 'Resumen', icon: LayoutDashboard, roles: ['admin', 'operador'] },
    { id: 'registros', label: 'Bitácora', icon: ClipboardList, roles: ['admin', 'operador'] },
    { id: 'graficos', label: 'Análisis', icon: BarChart3, roles: ['admin', 'operador'] },
    { id: 'importar', label: 'Ingesta ISAPI', icon: Database, roles: ['admin'] },
    { id: 'configuracion', label: 'Sistema', icon: Settings, roles: ['admin'] },
    { id: 'gestion', label: 'Gestión', icon: Users, roles: ['admin'] },
    { id: 'reporte', label: 'Reporte', icon: FileSignature, roles: ['admin', 'operador'] },
  ].filter(tab => tab.roles.includes(userRole));

  const getPageTitle = () => {
    switch(activeTab) {
      case 'resumen': return 'Dashboard Operativo';
      case 'registros': return 'Control de Tráfico';
      case 'graficos': return 'Monitor de Tráfico Dinámico';
      case 'importar': return 'Motor de Ingesta ISAPI';
      case 'configuracion': return 'Configuración de Nodos';
      case 'gestion': return 'Gestión y Normalización';
      case 'reporte': return 'Generación de Reportes';
      default: return 'Control';
    }
  };

  return (
    <div className="flex h-screen w-full bg-slate-50 text-slate-800 overflow-hidden font-sans">
      
      {/* Mobile Menu Overlay */}
      {isMobileMenuOpen && (
        <div 
          className="fixed inset-0 bg-slate-800/50 backdrop-blur-sm z-40 md:hidden"
          onClick={() => setIsMobileMenuOpen(false)}
        />
      )}

      {/* Sidebar Navigation */}
      <aside 
        className={`fixed md:relative z-50 flex flex-col h-full bg-white shadow-xl md:shadow-none transition-all duration-300 ease-in-out shrink-0 whitespace-nowrap
          ${isMobileMenuOpen ? 'translate-x-0 w-64 border-r border-slate-200' : '-translate-x-full w-64 md:translate-x-0'} 
          ${isDesktopMenuOpen ? 'md:w-64 border-r border-slate-200' : 'md:w-0 md:border-none overflow-hidden'}
        `}
      >
        
        {/* Sidebar Header / Logo */}
        <div className="p-6 border-b border-slate-100 flex items-center justify-between md:justify-start gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-700 text-white flex items-center justify-center shadow-md shadow-blue-700/20">
              <span className="font-black text-lg">S</span>
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-black text-slate-800 tracking-tight leading-none mb-1">Control</span>
              <span className="text-[9px] text-slate-400 uppercase tracking-widest font-bold leading-none">Panel Central</span>
            </div>
          </div>
          <button 
            className="md:hidden text-slate-400 hover:text-slate-600"
            onClick={() => setIsMobileMenuOpen(false)}
          >
            <X size={20} />
          </button>
        </div>

        {/* Sidebar Links */}
        <nav className="flex-1 overflow-y-auto py-6 px-4 space-y-1.5 custom-scrollbar">
          <span className="text-[10px] font-black text-slate-400 uppercase tracking-widest px-3 mb-4 block">Módulos</span>
          {NAVIGATION_TABS.map(tab => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => {
                  setActiveTab(tab.id);
                  setIsMobileMenuOpen(false);
                  setIsDesktopMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-bold transition-all duration-200 ${
                  isActive 
                    ? 'bg-blue-50 text-blue-700 shadow-sm' 
                    : 'text-slate-500 hover:bg-slate-50 hover:text-slate-700'
                }`}
              >
                <Icon size={18} className={isActive ? 'text-blue-600' : 'text-slate-400'} />
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Sidebar Footer / User */}
        <div className="p-4 border-t border-slate-100">
          <div className="flex items-center justify-between bg-slate-50 p-3 rounded-xl border border-slate-100">
            <div className="flex flex-col truncate pr-2">
              <span className="text-[11px] font-black text-slate-700 truncate">{user?.nombre || user?.username}</span>
              <span className="text-[9px] font-bold text-slate-400 uppercase tracking-wider">Administrador</span>
            </div>
            <button 
              onClick={handleLogout}
              className="p-2 shrink-0 bg-white hover:bg-rose-50 text-slate-400 hover:text-rose-600 rounded-lg border border-slate-200 hover:border-rose-200 transition-colors shadow-sm"
              title="Cerrar Sesión"
            >
              <LogOut size={14} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Canvas */}
      <main className="flex-1 flex flex-col min-w-0 bg-slate-50 relative">
        
        {/* Top Header */}
        <header className="h-16 md:h-20 bg-white border-b border-slate-200 flex items-center justify-between px-4 md:px-8 z-10 shrink-0">
          <div className="flex items-center gap-4">
            <button 
              className="p-2 text-slate-500 hover:bg-slate-100 rounded-lg transition-colors"
              onClick={() => {
                if (window.innerWidth < 768) {
                  setIsMobileMenuOpen(true);
                } else {
                  setIsDesktopMenuOpen(!isDesktopMenuOpen);
                }
              }}
            >
              <Menu size={20} />
            </button>
            <h1 className="text-lg md:text-xl font-black text-slate-800 tracking-tight flex items-center gap-2">
              {getPageTitle()}
            </h1>
          </div>
          
          <div className="hidden md:flex items-center gap-2 text-[11px] font-bold text-slate-500 bg-slate-50 px-4 py-2 rounded-lg border border-slate-100">
            <span className="uppercase tracking-widest text-emerald-600 mr-2 flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
              En Línea
            </span>
            {new Date().toLocaleDateString()} — {new Date().toLocaleTimeString()}
          </div>
        </header>

        {/* Dynamic Content Area */}
        <div className="flex-1 overflow-y-auto custom-scrollbar p-4 md:p-8">
          <div className="mx-auto max-w-7xl animate-in fade-in slide-in-from-bottom-4 duration-500">
            {activeTab === 'resumen' && (
              <div className="space-y-8">
                <KPIStats summary={summary} />
                <DataTable 
                  data={personasClean} 
                  page={page} 
                  setPage={setPage} 
                  total={total} 
                  searchTerm={searchTerm}
                  onSearch={handleSearch}
                  pageSize={pageSize}
                  onSizeChange={handleSizeChange}
                  departamento={departamento}
                  onDepartamentoChange={(val) => { setDepartamento(val); setPage(1); }}
                  departamentos={departamentos}
                  fecha={fecha}
                  onFechaChange={(val) => { setFecha(val); setPage(1); }}
                />
              </div>
            )}
            
            {activeTab === 'registros' && (
              <div className="h-full min-h-[600px] flex flex-col">
                <DataTable 
                  data={personas} 
                  page={page} 
                  setPage={setPage} 
                  total={total} 
                  searchTerm={searchTerm}
                  onSearch={handleSearch}
                  pageSize={pageSize}
                  onSizeChange={handleSizeChange}
                  departamento={departamento}
                  onDepartamentoChange={(val) => { setDepartamento(val); setPage(1); }}
                  departamentos={departamentos}
                  fecha={fecha}
                  onFechaChange={(val) => { setFecha(val); setPage(1); }}
                />
              </div>
            )}
            
            {activeTab === 'graficos' && (
              <AnalyticsView 
                charts={charts} 
                selectedDate={fecha} 
                analyticsSearch={analyticsSearch}
                onAnalyticsSearch={setAnalyticsSearch}
                token={token}
              />
            )}
            
            {activeTab === 'importar' && <ImportView token={token} />}
            {activeTab === 'configuracion' && <ConfigView token={token} />}
            {activeTab === 'gestion' && <EditView token={token} />}
            {activeTab === 'reporte' && (
              <ReportView 
                summary={summary} 
                charts={charts} 
                selectedDate={fecha}
                token={token}
              />
            )}
          </div>
        </div>
      </main>

      {/* Decorative Footprint */}
      <div className="fixed bottom-4 left-8 text-[10px] font-bold text-slate-300 uppercase tracking-widest hidden lg:block">
        © 2026 Oficina de Tecnologia e Informacion // Polaris Interface
      </div>
    </div>
  );
};

export default App;
