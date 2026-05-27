"""
Endpoint piloto para gestión de nodos potentes usando pydo
"""
from fastapi import APIRouter, Header, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
import logging
import os

from ..services.nodo_potente_service import NodoPotenteService

router = APIRouter(tags=["nodo-potente"])
logger = logging.getLogger(__name__)

API_KEY = os.getenv("API_KEY", "")


class ActivarNodoRequest(BaseModel):
    """Request para activar nodo potente"""
    event_id: str = Field(..., description="ID único del evento")
    size: str = Field(
        default="s-4vcpu-8gb",
        description="Tamaño del nodo (slug de DigitalOcean)"
    )
    count: int = Field(default=1, ge=1, le=10, description="Número de nodos")
    cpus: str = Field(default="4vcpu", description="CPUs del nodo")
    memory: str = Field(default="8gb", description="Memoria del nodo")
    workers: int = Field(default=4, ge=1, le=20, description="Workers de la app")
    replicas: int = Field(default=1, ge=1, le=10, description="Réplicas del deployment")
    
    @field_validator('cpus')
    @classmethod
    def validar_cpus(cls, v: str) -> str:
        """Valida formato de CPUs"""
        if not v.endswith("vcpu") or not v[:-4].isdigit():
            raise ValueError("cpus debe tener formato como '4vcpu'")
        return v
    
    @field_validator('memory')
    @classmethod
    def validar_memory(cls, v: str) -> str:
        """Valida formato de memoria"""
        if not v.endswith("gb") or not v[:-2].isdigit():
            raise ValueError("memory debe tener formato como '8gb'")
        return v


# ==================== Funciones Background ====================

def proceso_activar_nodo_background(
    event_id: str,
    size: str,
    count: int,
    cpus: str,
    memory: str,
    workers: int,
    replicas: int
):
    """
    Proceso completo de activación en background.
    Esto evita timeouts en el cliente mientras se crean/configuran los nodos.
    """
    try:
        logger.info(
            f"[Background] Iniciando activación para evento: {event_id} "
            f"(size={size}, count={count}, cpus={cpus}, memory={memory})"
        )
        
        service = NodoPotenteService()
        
        resultado = service.crear_o_replicar_nodo_potente(
            event_id=event_id,
            size=size,
            count=count,
            cpus=cpus,
            memory=memory,
            workers=workers,
            replicas=replicas
        )
        
        logger.info(
            f"[Background] ✅ Activación completada para evento {event_id}: "
            f"acción={resultado['accion']}, pool={resultado.get('pool_name', 'N/A')}"
        )
        
    except Exception as e:
        logger.error(
            f"[Background] ❌ Error en activación para evento {event_id}: {str(e)}",
            exc_info=True
        )


def proceso_desactivar_nodo_background(event_id: str):
    """
    Proceso completo de desactivación en background.
    Esto evita timeouts al eliminar nodos y revertir configuración.
    """
    try:
        logger.info(f"[Background] Iniciando desactivación para evento: {event_id}")
        
        service = NodoPotenteService()
        
        resultado = service.eliminar_nodo_potente_evento(event_id=event_id)
        
        mensaje = f"Pool {resultado['accion']}"
        if resultado.get("revertido_a_base"):
            mensaje += " y configuración revertida a nodo base"
        
        logger.info(f"[Background] ✅ Desactivación completada: {mensaje}")
        
    except Exception as e:
        logger.error(
            f"[Background] ❌ Error en desactivación para evento {event_id}: {str(e)}",
            exc_info=True
        )


@router.post("/nodo-potente/activar")
async def activar_nodo_potente(
    request: ActivarNodoRequest,
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(...)
):
    """
    Activa un nodo potente para un evento de forma asíncrona.
    
    - Devuelve respuesta inmediata sin esperar a que termine el proceso
    - El proceso completo se ejecuta en background (2-5 minutos)
    - Usa el endpoint /nodo-potente/estado para monitorear el progreso
    
    Proceso en background:
    - Si ya existe un pool activo: replica aumentando el count
    - Si no existe: crea un nuevo pool
    - Espera a que los nodos estén listos
    - Actualiza automáticamente el deployment para usar los nodos potentes
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        # Validación rápida: verificar conectividad
        service = NodoPotenteService()
        if not service.do_client:
            raise HTTPException(
                status_code=500,
                detail="No se pudo conectar con DigitalOcean"
            )
        
        # Agregar tarea en background
        background_tasks.add_task(
            proceso_activar_nodo_background,
            event_id=request.event_id,
            size=request.size,
            count=request.count,
            cpus=request.cpus,
            memory=request.memory,
            workers=request.workers,
            replicas=request.replicas
        )
        
        logger.info(f"✅ Activación en background iniciada para evento: {request.event_id}")
        
        # Respuesta inmediata
        return {
            "status": "processing",
            "mensaje": f"Activación del nodo para evento '{request.event_id}' iniciada en background",
            "event_id": request.event_id,
            "configuracion": {
                "size": request.size,
                "count": request.count,
                "cpus": request.cpus,
                "memory": request.memory,
                "workers": request.workers,
                "replicas": request.replicas
            },
            "monitor_endpoint": "/api/nodo-potente/estado",
            "tiempo_estimado": "2-5 minutos",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error iniciando activación: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error iniciando activación: {str(e)}"
        )


@router.delete("/nodo-potente/desactivar/{event_id}")
async def desactivar_nodo_potente(
    event_id: str,
    background_tasks: BackgroundTasks,
    x_api_key: str = Header(...)
):
    """
    Desactiva el nodo potente de un evento específico de forma asíncrona.
    
    - Devuelve respuesta inmediata sin esperar a que termine el proceso
    - El proceso completo se ejecuta en background (1-3 minutos)
    - Usa el endpoint /nodo-potente/estado para verificar que se eliminó
    
    Proceso en background:
    - Limpia etiquetas de nodos
    - Elimina el pool del evento
    - Si era el último evento: revierte automáticamente a configuración base
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        # Validación rápida: verificar conectividad
        service = NodoPotenteService()
        if not service.do_client:
            raise HTTPException(
                status_code=500,
                detail="No se pudo conectar con DigitalOcean"
            )
        
        # Agregar tarea en background
        background_tasks.add_task(
            proceso_desactivar_nodo_background,
            event_id=event_id
        )
        
        logger.info(f"✅ Desactivación en background iniciada para evento: {event_id}")
        
        # Respuesta inmediata
        return {
            "status": "processing",
            "mensaje": f"Desactivación del nodo para evento '{event_id}' iniciada en background",
            "event_id": event_id,
            "monitor_endpoint": "/api/nodo-potente/estado",
            "tiempo_estimado": "1-3 minutos",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Error iniciando desactivación: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error iniciando desactivación: {str(e)}"
        )


@router.get("/nodo-potente/estado")
async def obtener_estado_nodos(
    x_api_key: str = Header(...)
):
    """
    Obtiene el estado actual de los nodos potentes.
    
    Returns:
        Información sobre pools activos, nodos y estado general
    """
    if not API_KEY:
        raise HTTPException(status_code=500, detail="API_KEY no configurado en entorno")
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API key inválida")
    
    try:
        service = NodoPotenteService()
        
        estado = service.obtener_estado_actual()
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            **estado
        }
        
    except Exception as e:
        logger.error(f"Error obteniendo estado: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error obteniendo estado: {str(e)}"
        )
