import os
import threading
import time
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import routers
from app.api.v1.auth import router as auth_router
from app.api.v1.upload import router as upload_router
from app.api.v1.hikvision import router as hikvision_router
from app.api.v1.config_devices import router as config_devices_router
from app.api.v1.stats import router as stats_router
from app.api.v1.personas import router as personas_router
from app.api.v1.archive import router as archive_router
from app.api.v1.reports import router as reports_router

app = FastAPI(title="SmartAccess API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router, prefix="/api")
app.include_router(upload_router, prefix="/api")
app.include_router(hikvision_router, prefix="/api")
app.include_router(config_devices_router, prefix="/api")
app.include_router(stats_router, prefix="/api")
app.include_router(personas_router, prefix="/api")
app.include_router(archive_router, prefix="/api")
app.include_router(reports_router, prefix="/api")

def start_hikvision_sync_worker():
    def worker_loop():
        # Esperar a que el servidor inicie
        time.sleep(5)
        while True:
            if os.getenv("HIKVISION_AUTO_SYNC", "true").lower() == "true":
                try:
                    interval = int(os.getenv("HIKVISION_AUTO_SYNC_INTERVAL", "30"))
                    print(f"[Sync Worker] Iniciando sincronización automática (últimos {interval} minutos)...")
                    from app.services.hikvision_sync import sync_all_devices
                    res = sync_all_devices(duration_minutes=interval + 5)
                    print(f"[Sync Worker] Resultado: {res}")
                except Exception as e:
                    print(f"[Sync Worker] Error en loop: {e}")
            else:
                interval = 30
            
            interval_sec = int(os.getenv("HIKVISION_AUTO_SYNC_INTERVAL", "30")) * 60
            time.sleep(interval_sec)

    t = threading.Thread(target=worker_loop, daemon=True)
    t.start()

@app.on_event("startup")
def startup_event():
    start_hikvision_sync_worker()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
