"""
Endpoints para gestión de eventos programados con CronJobs.
Usa CronJobManager para crear/eliminar CronJobs de forma limpia.
"""
import logging
import os
from fastapi import APIRouter, Header, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from datetime import timezone, datetime
from typing import Optional

from ..services.cronjob_manager import CronJobManager

API_KEY = os.getenv("API_KEY", "")

router = APIRouter(tags=["eventos-programados"])
logger = logging.getLogger(__name__)


class EventoRequest(BaseModel):
    """Request para programar un evento con nodos potentes"""
    event_id: str = Field(..., description="ID único del evento")
    start: datetime = Field(..., description="Fecha/hora de inicio del evento")
    end: datetime = Field(..., description="Fecha/hora de fin del evento")
    size: str = Field(
        default="s-4vcpu-8gb",
        description="Tamaño del nodo (slug de DigitalOcean)"
    )
    count: int = Field(default=1, ge=1, le=10, description="Número de nodos")
    cpus: str = Field(default="4vcpu", description="CPUs del nodo")
    memory: str = Field(default="8gb", description="Memoria del nodo")
    workers: int = Field(default=4, ge=1, le=20, description="Workers de la app")
    replicas: int = Field(default=1, ge=1, le=10, description="Réplicas del deployment")


# ==================== Funciones Background ====================

def proceso_crear_cronjobs_background(evento: EventoRequest):
    """
    Crea CronJobs en background para evitar timeouts.
    Los CronJobs llamarán a /nodo-potente/activar y /nodo-potente/desactivar
    """
    try:
        logger.info(
            f"[Background] Creando CronJobs para evento: {evento.event_id}"
        )
        
        manager = CronJobManager()
        
        resultado = manager.crear_cronjobs_evento(
            event_id=evento.event_id,
            start_datetime=evento.start,
            end_datetime=evento.end,
            size=evento.size,
            count=evento.count,
            cpus=evento.cpus,
            memory=evento.memory,
            workers=evento.workers,
            replicas=evento.replicas
        )
        
        logger.info(
            f"[Background] ✅ CronJobs creados para evento {evento.event_id}: "
            f"activación={resultado['activacion']['name']}, "
            f"desactivación={resultado['desactivacion']['name']}"
        )
        
    except Exception as e:
        logger.error(
            f"[Background] ❌ Error creando CronJobs para evento {evento.event_id}: {str(e)}",
            exc_info=True
        )


# ==================== Endpoints ====================

@router.post("/eventos/crear-cronjob")
async def crear_cronjob_evento(
    evento: EventoRequest,
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(...)
):
    """
    Programa un evento para activar/desactivar nodos potentes automáticamente.
    
    Crea dos CronJobs:
    - Uno para activar el nodo potente a la hora de inicio
    - Otro para desactivar el nodo potente a la hora de fin
    
    Los CronJobs simplemente llaman a los endpoints /nodo-potente/activar
    y /nodo-potente/desactivar, delegando toda la lógica al servicio.
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    # Validar datos del evento
    if not evento.event_id:
        raise HTTPException(status_code=400, detail="event_id es requerido")
    
    if evento.end <= evento.start:
        raise HTTPException(
            status_code=400,
            detail="La fecha de fin debe ser posterior a la de inicio"
        )
    
    # Ejecutar creación en background para evitar timeout
    background_tasks.add_task(proceso_crear_cronjobs_background, evento)
    
    logger.info(f"✅ Solicitud de CronJobs aceptada para evento: {evento.event_id}")
    
    return {
        "status": "processing",
        "mensaje": f"CronJobs para evento '{evento.event_id}' en proceso de creación",
        "event_id": evento.event_id,
        "start_time": evento.start.isoformat(),
        "end_time": evento.end.isoformat(),
        "monitor_endpoint": "/api/eventos/cronjobs",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@router.delete("/eventos/cronjob/{event_id}")
async def cancelar_evento_programado(
    event_id: str,
    x_api_key: str = Header(...)
):
    """
    Cancela un evento programado eliminando sus CronJobs.
    
    Elimina tanto el CronJob de activación como el de desactivación.
    El evento no se ejecutará si aún no ha comenzado.
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        manager = CronJobManager()
        resultados = manager.eliminar_cronjobs_evento(event_id)
        
        eliminados = sum(1 for r in resultados if r["deleted"])
        
        if eliminados == 0:
            raise HTTPException(
                status_code=404,
                detail=f"No se encontraron CronJobs para el evento '{event_id}'"
            )
        
        logger.info(f"✅ Evento {event_id} cancelado: {eliminados} CronJobs eliminados")
        
        return {
            "mensaje": f"Evento '{event_id}' cancelado exitosamente",
            "cronjobs_eliminados": eliminados,
            "detalles": resultados,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelando evento: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error cancelando evento: {str(e)}"
        )


@router.patch("/eventos/cronjob/{event_id}/suspender")
async def suspender_evento_programado(
    event_id: str,
    x_api_key: str = Header(...)
):
    """
    Suspende (pausa) los CronJobs de un evento sin eliminarlos.
    
    Útil para posponer un evento temporalmente.
    Los CronJobs no se ejecutarán hasta que sean reactivados.
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        manager = CronJobManager()
        resultados = manager.suspender_cronjobs_evento(event_id)
        
        suspendidos = sum(1 for r in resultados if r["suspended"])
        
        if suspendidos == 0:
            raise HTTPException(
                status_code=404,
                detail=f"No se encontraron CronJobs para el evento '{event_id}'"
            )
        
        logger.info(f"⏸️  Evento {event_id} suspendido: {suspendidos} CronJobs pausados")
        
        return {
            "mensaje": f"Evento '{event_id}' suspendido exitosamente",
            "cronjobs_suspendidos": suspendidos,
            "detalles": resultados,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error suspendiendo evento: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error suspendiendo evento: {str(e)}"
        )


@router.patch("/eventos/cronjob/{event_id}/reactivar")
async def reactivar_evento_programado(
    event_id: str,
    x_api_key: str = Header(...)
):
    """
    Reactiva los CronJobs suspendidos de un evento.
    
    Los CronJobs volverán a ejecutarse según su programación.
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        manager = CronJobManager()
        resultados = manager.reactivar_cronjobs_evento(event_id)
        
        reactivados = sum(1 for r in resultados if not r.get("suspended", True))
        
        if reactivados == 0:
            raise HTTPException(
                status_code=404,
                detail=f"No se encontraron CronJobs para el evento '{event_id}'"
            )
        
        logger.info(f"▶️  Evento {event_id} reactivado: {reactivados} CronJobs reanudados")
        
        return {
            "mensaje": f"Evento '{event_id}' reactivado exitosamente",
            "cronjobs_reactivados": reactivados,
            "detalles": resultados,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error reactivando evento: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error reactivando evento: {str(e)}"
        )


@router.get("/eventos/cronjobs")
async def listar_eventos_programados(
    x_api_key: str = Header(...)
):
    """
    Lista todos los eventos programados con sus CronJobs activos.
    
    Muestra información sobre:
    - Eventos programados
    - Horarios de activación/desactivación
    - Estado de cada CronJob (activo, suspendido, última ejecución)
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        manager = CronJobManager()
        eventos = manager.listar_cronjobs_eventos()
        
        return {
            "total_eventos": len(eventos),
            "eventos": eventos,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error listando eventos: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error listando eventos: {str(e)}"
        )


@router.get("/eventos/cronjob/{event_id}")
async def obtener_info_evento(
    event_id: str,
    x_api_key: str = Header(...)
):
    """
    Obtiene información detallada de los CronJobs de un evento específico.
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        manager = CronJobManager()
        
        # Buscar ambos CronJobs del evento
        info_activacion = manager.obtener_cronjob(f"activate-event-{event_id}")
        info_desactivacion = manager.obtener_cronjob(f"deactivate-event-{event_id}")
        
        if not info_activacion and not info_desactivacion:
            raise HTTPException(
                status_code=404,
                detail=f"No se encontraron CronJobs para el evento '{event_id}'"
            )
        
        return {
            "event_id": event_id,
            "activacion": info_activacion,
            "desactivacion": info_desactivacion,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error obteniendo info de evento: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error obteniendo información: {str(e)}"
        )
