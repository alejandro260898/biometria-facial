"""
Endpoints de métricas y dashboard para monitoreo biométrico.
Proporciona KPIs, estadísticas y visualizaciones para pilotos.
"""

from fastapi import APIRouter, HTTPException, Query, Header, Depends
from fastapi.responses import HTMLResponse
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import json

# from ..services.metrics_store import get_metrics_store, obtener_metricas_completo
# Usaremos el servicio de biometria_db que ya está en uso y mejorado
from ..services.biometria_db import obtener_metricas
from ..settings_biometria import settings


router = APIRouter(tags=["metrics"])


def verify_auth_token(auth_token: Optional[str] = Header(None)) -> bool:
    """Verificar token de autenticación para endpoints de métricas."""
    if not settings.ENABLE_DASHBOARD:
        raise HTTPException(status_code=404, detail="Dashboard deshabilitado")
    
    if settings.DASHBOARD_AUTH_TOKEN and auth_token != settings.DASHBOARD_AUTH_TOKEN:
        raise HTTPException(status_code=401, detail="Token de autenticación inválido")
    
    return True


@router.get("/metrics/config")
async def get_config():
    """Obtener configuración activa del sistema biométrico."""
    return {
        "threshold_identify": settings.THRESHOLD,
        "delta_min": settings.TOP2_DELTA_MIN,
        "detector_backend": settings.DETECTOR_BACKEND,
        "model_name": settings.MODEL_NAME,
        "distance_metric": settings.DISTANCE_METRIC,
        "max_workers": settings.MAX_WORKERS,
        "warmup_index": settings.WARMUP_INDEX,
        "biometria_v2_enabled": settings.BIOMETRIA_V2_ENABLED,
        "metrics_enabled": settings.METRICS_ENABLED,
        "dashboard_enabled": settings.ENABLE_DASHBOARD,
        "profiles": {
            "acceso": {
                "detector": settings.PROFILES["acceso"]["detector"],
                "min_face": settings.PROFILES["acceso"]["min_face"],
                "blur_limit": settings.PROFILES["acceso"]["blur_limit"],
                "quality_min": settings.PROFILES["acceso"]["quality_min"]
            },
            "registro": {
                "detector": settings.PROFILES["registro"]["detector"],
                "min_face": settings.PROFILES["registro"]["min_face"],
                "blur_limit": settings.PROFILES["registro"]["blur_limit"],
                "quality_min": settings.PROFILES["registro"]["quality_min"]
            }
        },
        "metrics_config": {
            "store_type": settings.METRICS_STORE_TYPE,
            "retention_days": settings.METRICS_RETENTION_DAYS,
            "json_logging": settings.ENABLE_JSON_LOGGING
        }
    }


@router.get("/metrics/summary")
async def get_summary(
    window: str = Query("24h", description="Ventana de tiempo: 1h, 24h, 7d, 30d"),
    auth: bool = Depends(verify_auth_token)
):
    """Obtener KPIs agregados y estadísticas resumidas."""
    try:
        # Calcular fechas según ventana
        now = datetime.now()
        if window == "1h":
            start_date = now - timedelta(hours=1)
        elif window == "24h":
            start_date = now - timedelta(days=1)
        elif window == "7d":
            start_date = now - timedelta(days=7)
        elif window == "30d":
            start_date = now - timedelta(days=30)
        else:
            start_date = now - timedelta(days=1)  # default
        
        # Obtener métricas usando el servicio unificado
        result = await obtener_metricas(filters={"date_from": start_date, "date_to": now}, limit=5000)
        if "error" in result:
            raise HTTPException(status_code=500, detail=result["error"])
        
        events = result.get("data", [])

        # Procesar eventos para calcular estadísticas
        stats = {
            "total_events": len(events),
            "registros": 0,
            "identificaciones": 0,
            "accepts": 0,
            "rejects": 0,
            "total_latency": 0,
            "latencies": [],
            "scores": [],
            "client_ids": set()
        }

        for event in events:
            stats["client_ids"].add(event.get("client_id"))
            payload_val = event.get("payload", "{}")
            try:
                # Neon devuelve payload como dict (jsonb); legacy puede ser string
                if isinstance(payload_val, dict):
                    payload = payload_val
                else:
                    payload = json.loads(str(payload_val).replace(';', ','))
            except (json.JSONDecodeError, TypeError):
                continue

            event_type = event.get("event_type")
            if event_type == "registro":
                stats["registros"] += 1
            elif event_type == "identificar":
                stats["identificaciones"] += 1
                decision = payload.get("decision")
                if decision == "accept":
                    stats["accepts"] += 1
                elif decision == "reject":
                    stats["rejects"] += 1
                
                latency = payload.get("latency_ms_total", 0)
                if latency:
                    stats["total_latency"] += latency
                    stats["latencies"].append(latency)
                
                score = payload.get("top1_score_raw")
                if score is not None:
                    stats["scores"].append(score)

        # KPIs principales
        success_rate = (stats["accepts"] / max(1, stats["identificaciones"])) * 100 if stats["identificaciones"] > 0 else 0
        avg_latency = stats["total_latency"] / max(1, len(stats["latencies"])) if stats["latencies"] else 0
        avg_score = sum(stats["scores"]) / max(1, len(stats["scores"])) if stats["scores"] else 0
        
        return {
            "window": window,
            "period": {
                "start": start_date.isoformat(),
                "end": now.isoformat()
            },
            "kpis": {
                "total_events": stats["total_events"],
                "registros": stats["registros"],
                "identificaciones": stats["identificaciones"],
                "success_rate_percent": round(success_rate, 2),
                "far_percent": round(100 - success_rate, 2), # Aproximación simple
                "frr_percent": 0,
                "avg_latency_ms": round(avg_latency, 1),
                "avg_score": round(avg_score, 3)
            },
            "latency_stats": {
                "avg_ms": round(avg_latency, 1),
                "min_ms": min(stats["latencies"]) if stats["latencies"] else 0,
                "max_ms": max(stats["latencies"]) if stats["latencies"] else 0
            },
            "decisions": {
                "accepts": stats["accepts"],
                "rejects": stats["rejects"],
                "accept_rate": round(success_rate, 2)
            },
            "sessions": {
                "unique_sessions": len(stats["client_ids"]),
                "avg_events_per_session": round(stats["total_events"] / max(1, len(stats["client_ids"])), 1)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo resumen: {str(e)}")


@router.get("/metrics/raw")
async def get_raw_metrics(
    limit: int = Query(1000, description="Número máximo de eventos"),
    offset: int = Query(0, description="Offset para paginación"),
    event_type: Optional[str] = Query(None, description="Filtrar por tipo: registro, identificar"),
    start_date: Optional[str] = Query(None, description="Fecha inicio (ISO format)"),
    end_date: Optional[str] = Query(None, description="Fecha fin (ISO format)"),
    auth: bool = Depends(verify_auth_token)
):
    """Obtener eventos métricos crudos paginados."""
    try:
        # Parsear fechas a datetime
        start_dt = datetime.fromisoformat(start_date.replace('Z', '+00:00')) if start_date else None
        end_dt = datetime.fromisoformat(end_date.replace('Z', '+00:00')) if end_date else None
        
        filters = {
            "event_type": event_type,
            "date_from": start_dt,
            "date_to": end_dt,
        }
        active_filters = {k: v for k, v in filters.items() if v is not None}

        result = await obtener_metricas(limit=limit + offset, filters=active_filters)
        if "error" in result:
            raise HTTPException(status_code=500, detail=result["error"])

        events = result.get("data", [])

        # Aplicar paginación (offset) manualmente
        paginated_events = events[offset:]
        
        # Limpiar y parsear payload
        clean_events = []
        for event in paginated_events:
            try:
                payload_val = event.get("payload", "{}")
                if isinstance(payload_val, dict):
                    payload = payload_val
                else:
                    payload = json.loads(str(payload_val).replace(';', ','))
            except (json.JSONDecodeError, AttributeError, TypeError):
                payload = {"error": "payload_malformed"}
                
            clean_event = {
                "id": event.get("id"),
                "timestamp": event.get("fecha"),
                "event_type": event.get("event_type"),
                "correlation_id": event.get("correlation_id"),
                "client_id": event.get("client_id"),
                "device_model": event.get("device_model"),
                "app_version": event.get("app_version"),
                "payload": payload
            }
            clean_events.append(clean_event)
        
        return {
            "events": clean_events[:limit], # Aplicar el limit final
            "pagination": {
                "limit": limit,
                "offset": offset,
                "count": len(clean_events[:limit]),
                "has_more": len(events) > (offset + limit)
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo métricas crudas: {str(e)}")


@router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(
    auth: bool = Depends(verify_auth_token)
):
    """Dashboard visual con gráficas y KPIs."""
    
    html_content = """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Dashboard Biométrico - Métricas</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
        <style>
            body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; }
            .header { text-align: center; margin-bottom: 30px; }
            .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
            .kpi-card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }
            .kpi-value { font-size: 2em; font-weight: bold; color: #2c3e50; }
            .kpi-label { color: #7f8c8d; margin-top: 5px; }
            .chart-container { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }
            .chart-title { font-size: 1.2em; margin-bottom: 15px; color: #2c3e50; }
            .filters { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }
            .filter-group { display: inline-block; margin-right: 20px; }
            .filter-group label { display: block; margin-bottom: 5px; color: #2c3e50; }
            .filter-group select, .filter-group input { padding: 8px; border: 1px solid #ddd; border-radius: 4px; }
            .btn { background: #3498db; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; }
            .btn:hover { background: #2980b9; }
            .status-success { color: #27ae60; }
            .status-warning { color: #f39c12; }
            .status-error { color: #e74c3c; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🔐 Dashboard Biométrico</h1>
                <p>Métricas en tiempo real para pilotos</p>
            </div>
            
            <div class="filters">
                <div class="filter-group">
                    <label>Ventana de tiempo:</label>
                    <select id="timeWindow">
                        <option value="1h">Última hora</option>
                        <option value="24h" selected>Últimas 24h</option>
                        <option value="7d">Últimos 7 días</option>
                        <option value="30d">Últimos 30 días</option>
                    </select>
                </div>
                <div class="filter-group">
                    <label>Tipo de evento:</label>
                    <select id="eventType">
                        <option value="">Todos</option>
                        <option value="registro">Registro</option>
                        <option value="identificar">Identificación</option>
                    </select>
                </div>
                <button class="btn" onclick="loadData()">Actualizar</button>
            </div>
            
            <div class="kpi-grid" id="kpiGrid">
                <!-- KPIs se cargarán dinámicamente -->
            </div>
            
            <div class="chart-container">
                <div class="chart-title">📊 Eventos por Tipo</div>
                <canvas id="eventsChart"></canvas>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">⚡ Latencia Promedio</div>
                <canvas id="latencyChart"></canvas>
            </div>
            
            <div class="chart-container">
                <div class="chart-title">🎯 Distribución de Scores</div>
                <canvas id="scoresChart"></canvas>
            </div>
        </div>
        
        <script>
            let eventsChart, latencyChart, scoresChart;
            
            async function loadData() {
                const timeWindow = document.getElementById('timeWindow').value;
                const eventType = document.getElementById('eventType').value;
                
                try {
                    // Cargar resumen
                    const summaryResponse = await fetch(`/api/metrics/summary?window=${timeWindow}`);
                    const summary = await summaryResponse.json();
                    
                    // Cargar datos crudos
                    let rawUrl = `/api/metrics/raw?limit=1000&offset=0`;
                    if (eventType) rawUrl += `&event_type=${eventType}`;
                    const rawResponse = await fetch(rawUrl);
                    const raw = await rawResponse.json();
                    
                    updateKPIs(summary);
                    updateCharts(summary, raw);
                } catch (error) {
                    console.error('Error cargando datos:', error);
                }
            }
            
            function updateKPIs(summary) {
                const kpis = summary.kpis;
                const grid = document.getElementById('kpiGrid');
                
                grid.innerHTML = `
                    <div class="kpi-card">
                        <div class="kpi-value">${kpis.total_events}</div>
                        <div class="kpi-label">Total Eventos</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-value status-success">${kpis.success_rate_percent}%</div>
                        <div class="kpi-label">Tasa de Éxito</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-value">${kpis.avg_latency_ms}ms</div>
                        <div class="kpi-label">Latencia Promedio</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-value">${kpis.far_percent}%</div>
                        <div class="kpi-label">FAR (Aprox.)</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-value">${kpis.registros}</div>
                        <div class="kpi-label">Registros</div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-value">${kpis.identificaciones}</div>
                        <div class="kpi-label">Identificaciones</div>
                    </div>
                `;
            }
            
            function updateCharts(summary, raw) {
                // Gráfica de eventos por tipo
                const eventsCtx = document.getElementById('eventsChart').getContext('2d');
                if (eventsChart) eventsChart.destroy();
                eventsChart = new Chart(eventsCtx, {
                    type: 'doughnut',
                    data: {
                        labels: ['Registros', 'Identificaciones'],
                        datasets: [{
                            data: [summary.kpis.registros, summary.kpis.identificaciones],
                            backgroundColor: ['#3498db', '#e74c3c']
                        }]
                    },
                    options: { responsive: true }
                });
                
                // Gráfica de latencia
                const latencyCtx = document.getElementById('latencyChart').getContext('2d');
                if (latencyChart) latencyChart.destroy();
                latencyChart = new Chart(latencyCtx, {
                    type: 'bar',
                    data: {
                        labels: ['Promedio', 'Mínimo', 'Máximo'],
                        datasets: [{
                            label: 'Latencia (ms)',
                            data: [
                                summary.latency_stats.avg_ms,
                                summary.latency_stats.min_ms,
                                summary.latency_stats.max_ms
                            ],
                            backgroundColor: '#27ae60'
                        }]
                    },
                    options: { responsive: true, scales: { y: { beginAtZero: true } } }
                });
                
                // Gráfica de distribución de scores
                const scores = raw.events
                    .filter(e => e.event_type === 'identificar' && e.payload && e.payload.top1_score_raw)
                    .map(e => e.payload.top1_score_raw);
                
                const scoreChartContainer = document.getElementById('scoresChart').parentElement;
                if (scores.length > 0) {
                    scoreChartContainer.style.display = 'block';
                    const scoresCtx = document.getElementById('scoresChart').getContext('2d');
                    if (scoresChart) scoresChart.destroy();
                    // Chart.js no tiene un tipo 'histogram' nativo. Usaremos 'bar'.
                    // Necesitamos agrupar los scores en rangos (bins).
                    const bins = {};
                    const binSize = 0.05;
                    scores.forEach(score => {
                        const bin = Math.floor(score / binSize) * binSize;
                        const binLabel = bin.toFixed(2);
                        bins[binLabel] = (bins[binLabel] || 0) + 1;
                    });
                    
                    const sortedBins = Object.keys(bins).sort();
                    const labels = sortedBins;
                    const data = sortedBins.map(key => bins[key]);

                    scoresChart = new Chart(scoresCtx, {
                        type: 'bar',
                        data: {
                            labels: labels,
                            datasets: [{
                                label: 'Frecuencia de Scores',
                                data: data,
                                backgroundColor: 'rgba(52, 152, 219, 0.6)'
                            }]
                        },
                        options: {
                            responsive: true,
                            scales: {
                                x: { title: { display: true, text: 'Score (agrupado por ' + binSize + ')' } },
                                y: { title: { display: true, text: 'Número de Eventos' }, beginAtZero: true }
                            }
                        }
                    });
                } else {
                    scoreChartContainer.style.display = 'none';
                }
            }
            
            // Cargar datos al inicio
            loadData();
            
            // Auto-actualizar cada 30 segundos
            setInterval(loadData, 30000);
        </script>
    </body>
    </html>
    """
    
    return HTMLResponse(content=html_content)


@router.delete("/metrics/cleanup")
async def cleanup_metrics(
    auth: bool = Depends(verify_auth_token)
):
    """Limpiar eventos antiguos según configuración de retención."""
    # ESTA FUNCIONALIDAD QUEDA DESHABILITADA AL NO USAR METRICS_STORE
    # SE DEBERÍA IMPLEMENTAR UNA LÓGICA DE LIMPIEZA DIRECTA EN LA API DE EUREKA o DB
    raise HTTPException(status_code=501, detail="Funcionalidad de limpieza no implementada para el store actual.")
    try:
        # store = get_metrics_store()
        # deleted_count = await store.cleanup_old_events()
        
        return {
            "message": "Funcionalidad de limpieza no implementada",
            "retention_days": settings.METRICS_RETENTION_DAYS
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en limpieza: {str(e)}")


@router.get("/metrics/health")
async def metrics_health():
    """Health check para el sistema de métricas."""
    try:
        # store = get_metrics_store()
        
        # Verificar que la BD existe y es accesible a través de la función que usamos
        test_events = await obtener_metricas(limit=1)
        db_accessible = "error" not in test_events

        return {
            "status": "healthy" if db_accessible else "unhealthy",
            "metrics_enabled": settings.METRICS_ENABLED,
            "dashboard_enabled": settings.ENABLE_DASHBOARD,
            "store_type": "EurekaAcLog via API", # Reflejar el store actual
            "database_accessible": db_accessible,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "metrics_enabled": settings.METRICS_ENABLED,
            "dashboard_enabled": settings.ENABLE_DASHBOARD,
            "timestamp": datetime.now().isoformat()
        }

@router.get("/metrics/test")
async def test_metrics():
    # Este endpoint de prueba usaba una función que ya no existe.
    # Lo adaptamos para usar la nueva función.
    try:
        result = await obtener_metricas(limit=10)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo métricas: {str(e)}")