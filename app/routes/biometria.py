from fastapi import APIRouter, File, UploadFile, HTTPException
from typing import List, Optional
import asyncio
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from datetime import datetime, timezone

from ..controllers.BiometriaFacial import BiometriaFacial
from ..settings_biometria import settings
try:
    # Opcional: usar lógica v2 bajo feature flag
    from .biometria_v2 import registrar_v2 as _registrar_v2_handler, identificar_v2 as _identificar_v2_handler
except Exception:
    _registrar_v2_handler = None
    _identificar_v2_handler = None
import time
import json
import os
import httpx
from ..controllers.ArchivoController import ArchivoController
from ..controllers.FotoController import FotoController
from ..services.biometria_db import guardar_biometria, obtener_biometrias, convertir_embedding

router = APIRouter()

# Instancias de controladores
biometriaFacial = BiometriaFacial()
archivoController = ArchivoController()
fotoController = FotoController()

# ——————————————————————————————————————————————————————
# Parámetros globales para concurrencia y cache
# ——————————————————————————————————————————————————————

MAX_WORKERS = 4
sem = asyncio.Semaphore(MAX_WORKERS)

# Cache en memoria: {'data': [...], 'fetched_at': datetime_con_UTC}
_cache_embeddings = {
    "data": [],
    "vectors": None,           # matriz original (n x d)
    "vectors_norm": None,      # matriz normalizada (n x d)
    "ids": [],
    "nombres": [],
    "usuarios": [],
    "counts": [],
    "fetched_at": datetime.min.replace(tzinfo=timezone.utc)
}
CACHE_TTL_SECONDS = 300  # 5 minutos

# Telemetría básica
LOG_WEBHOOK_URL = os.getenv("LOG_WEBHOOK_URL", "")

async def _emit_log(event: str, payload: dict):
    try:
        log = {"event": event, **payload}
        if LOG_WEBHOOK_URL:
            async with httpx.AsyncClient() as client:
                await client.post(LOG_WEBHOOK_URL, json=log, timeout=2)
    except Exception:
        pass

# ——————————————————————————————————————————————————————
# Endpoint para invalidar caché manualmente (útil en QA)
# ——————————————————————————————————————————————————————

@router.post("/biometria/facial/cache/invalidate")
async def invalidate_cache():
    global _cache_embeddings
    _cache_embeddings = {
        "data": [],
        "vectors": None,
        "vectors_norm": None,
        "ids": [],
        "nombres": [],
        "usuarios": [],
        "counts": [],
        "fetched_at": datetime.min.replace(tzinfo=timezone.utc)
    }
    await _emit_log("cache_invalidated", {"manual": True})
    return {"ok": True, "mensaje": "Caché invalidado"}

# ——————————————————————————————————————————————————————
# Función auxiliar síncrona para convertir una foto a embedding
# ——————————————————————————————————————————————————————

def _sync_convertir_embedding(path_foto: str, algoritmo: Optional[str] = None, modelo: Optional[str] = None):
    """
    Ejecuta la función async convertirEmbedding en un nuevo event loop para obtener embedding.
    Devuelve el vector o {'error': mensaje}.
    """
    new_loop = asyncio.new_event_loop()
    try:
        if algoritmo and modelo:
            result = new_loop.run_until_complete(biometriaFacial.convertirEmbedding(path_foto, nom_modelo=modelo, algoritmo=algoritmo))
        else:
            result = new_loop.run_until_complete(biometriaFacial.convertirEmbedding(path_foto))
    finally:
        new_loop.close()
    return result

# ——————————————————————————————————————————————————————
# Función auxiliar para obtener y cachear la base de embeddings
# ——————————————————————————————————————————————————————

async def _get_cached_base_embeddings():
    global _cache_embeddings
    ahora = datetime.now(timezone.utc)
    if (ahora - _cache_embeddings["fetched_at"]).total_seconds() < CACHE_TTL_SECONDS:
        return _cache_embeddings["data"]

    respuesta = await obtener_biometrias()
    if "error" in respuesta:
        _cache_embeddings = {
            "data": [],
            "vectors": None,
            "vectors_norm": None,
            "ids": [],
            "nombres": [],
            "usuarios": [],
            "counts": [],
            "fetched_at": ahora
        }
        return []

    base_raw = respuesta.get("data", [])
    processed = []
    ids: list = []
    nombres: list[str] = []
    usuarios: list = []
    counts: list[int] = []
    vectors_list = []
    for u in base_raw:
        try:
            vector = convertir_embedding(u["biometria"])
            bid = str(u["id"])
            uid = str(u.get("userId") or u.get("usuario") or "")
            processed.append((bid, u["nombre"], uid, vector, int(u.get("count", 1))))
            ids.append(bid)
            nombres.append(u["nombre"])
            usuarios.append(uid)
            counts.append(int(u.get("count", 1)))
            vectors_list.append(vector)
        except Exception:
            continue

    vectors = None
    vectors_norm = None
    try:
        if vectors_list:
            vectors = np.vstack([np.asarray(v, dtype=np.float32) for v in vectors_list])
            # normalización por fila para coseno
            norms = np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-8
            vectors_norm = vectors / norms
    except Exception:
        vectors = None
        vectors_norm = None

    _cache_embeddings = {
        "data": processed,
        "vectors": vectors,
        "vectors_norm": vectors_norm,
        "ids": ids,
        "nombres": nombres,
        "usuarios": usuarios,
        "counts": counts,
        "fetched_at": ahora
    }
    return processed

# ——————————————————————————————————————————————————————
# ENDPOINT /registrar
# ——————————————————————————————————————————————————————

@router.post("/biometria/facial/registrar")
async def registrar(
    fotos: List[UploadFile] = File(..., description="Imágenes del rostro en diferentes ángulos"),
    id: str = None,
    user_id: str = "",
    usuario: int = 0,
    nombre: str = ""
):
    # user_id (UUID) es requerido; usuario (int) es legacy
    uid = user_id or (str(usuario) if usuario else "")
    # Enrutamiento por feature flag hacia v2
    if settings.BIOMETRIA_V2_ENABLED and _registrar_v2_handler is not None:
        return await _registrar_v2_handler(fotos=fotos, id=id, user_id=uid, nombre=nombre)
    if not uid:
        raise HTTPException(status_code=400, detail={"mensaje": "user_id (UUID) es requerido"})
    try:
        embeddings = []
        pesos_calidad = []
        errores = []

        loop = asyncio.get_event_loop()

        async def procesar_foto(foto: UploadFile):
            ruta_foto = archivoController.guardar(foto)
            async with sem:
                representacion = await loop.run_in_executor(None, _sync_convertir_embedding, ruta_foto)
            if isinstance(representacion, dict) and "error" in representacion:
                errores.append(representacion["error"])
                archivoController.eliminar(ruta_foto)
                return None, None
            peso, _ = fotoController.calcularPesoCalidad(ruta_foto)
            archivoController.eliminar(ruta_foto)
            return representacion, peso

        resultados = await asyncio.gather(*(procesar_foto(f) for f in fotos))

        for embedding, peso in resultados:
            if embedding is not None:
                embeddings.append(embedding)
                pesos_calidad.append(peso)

        if not embeddings:
            raise HTTPException(
                status_code=400,
                detail={"mensaje": "No se obtuvieron embeddings válidos", "errores": errores}
            )

        # Promedio final
        # El método calcularPromedioPonderado podría devolver un solo valor o una tupla
        if asyncio.iscoroutinefunction(biometriaFacial.calcularPromedioPonderado):
            resultado_promedio = await biometriaFacial.calcularPromedioPonderado(embeddings, pesos_calidad)
        else:
            resultado_promedio = biometriaFacial.calcularPromedioPonderado(embeddings, pesos_calidad)
            
        if isinstance(resultado_promedio, tuple) and len(resultado_promedio) == 2:
            embedding_final, count = resultado_promedio
        else:
            embedding_final = resultado_promedio
            count = len(embeddings)

        await guardar_biometria(
            user_id=uid,
            nombre=nombre,
            embedding=embedding_final,
            count=count,
            id=id,
        )

        return {
            "mensaje": "Registro exitoso",
            "total_embeddings_validados": len(embeddings),
            "errores": errores
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al registrar biometría: {str(e)}")

# ——————————————————————————————————————————————————————
# ENDPOINT /identificar
# ——————————————————————————————————————————————————————

@router.post("/biometria/facial/identificar")
async def identificar(
    foto: UploadFile = File(..., description="Imagen del rostro a identificar"),
    umbral: float = 0.6,
    algoritmo: Optional[str] = "retinaface",
    modelo: Optional[str] = "ArcFace",
):
    # Enrutamiento por feature flag hacia v2
    if settings.BIOMETRIA_V2_ENABLED and _identificar_v2_handler is not None:
        return await _identificar_v2_handler(
            foto=foto,
            umbral=umbral,
            detector=algoritmo,
            modelo=modelo,
        )
    try:
        t0 = time.perf_counter()
        loop = asyncio.get_event_loop()
        ruta_foto = archivoController.guardar(foto)
        t_io_save = time.perf_counter()
        async with sem:
            embedding_verificacion = await loop.run_in_executor(None, _sync_convertir_embedding, ruta_foto, algoritmo, modelo)
        archivoController.eliminar(ruta_foto)
        t_embed = time.perf_counter()

        if isinstance(embedding_verificacion, dict) and "error" in embedding_verificacion:
            raise HTTPException(status_code=400, detail={"mensaje": embedding_verificacion["error"]})

        try:
            emb_verif_arr = np.array(embedding_verificacion, dtype=np.float32).reshape(1, -1)
        except Exception:
            raise HTTPException(status_code=500, detail={"mensaje": "Error al formatear embedding de verificación"})

        base_data = await _get_cached_base_embeddings()
        if not base_data:
            raise HTTPException(status_code=404, detail={"mensaje": "Base biométrica vacía"})

        # Usar caché pre-normalizado si está disponible
        vectors = _cache_embeddings.get("vectors")
        vectors_norm = _cache_embeddings.get("vectors_norm")
        ids = _cache_embeddings.get("ids", [])
        nombres = _cache_embeddings.get("nombres", [])
        usuarios = _cache_embeddings.get("usuarios", [])
        counts = _cache_embeddings.get("counts", [])

        # Si tenemos normalizados, usamos np.dot para coseno; si no, fallback a sklearn
        emb_norm = emb_verif_arr / (np.linalg.norm(emb_verif_arr, axis=1, keepdims=True) + 1e-8)
        if vectors_norm is not None:
            simils = (vectors_norm @ emb_norm.T).flatten()
        else:
            simils = cosine_similarity(vectors, emb_verif_arr).flatten()
        idx_max = int(np.argmax(simils))
        mejor_similitud = float(simils[idx_max])
        t_sim = time.perf_counter()

        if mejor_similitud < umbral:
            await _emit_log("identificar_error", {"error": {"mensaje": "Rostro no reconocido", "similitud_max": mejor_similitud}})
            return {"mensaje": "Rostro no reconocido", "similitud_max": mejor_similitud}

        usuario_id = ids[idx_max]
        usuario_nombre = nombres[idx_max]
        usuario_handle = usuarios[idx_max]  # userId (UUID string)
        usuario_count = counts[idx_max]

        if mejor_similitud > 0.9 and usuario_count < 5:
            embedding_actual = vectors[idx_max].tolist()
            
            if asyncio.iscoroutinefunction(BiometriaFacial.actualizarEmbedding):
                embedding_actualizado, nuevo_count = await BiometriaFacial.actualizarEmbedding(
                    embedding_actual, embedding_verificacion, usuario_count
                )
            else:
                embedding_actualizado, nuevo_count = BiometriaFacial.actualizarEmbedding(
                    embedding_actual, embedding_verificacion, usuario_count
                )
                
            # Enviar actualización en background (no bloquear respuesta)
            try:
                asyncio.create_task(guardar_biometria(
                    user_id=usuario_handle,
                    nombre=usuario_nombre,
                    embedding=embedding_actualizado,
                    count=nuevo_count,
                    id=usuario_id,
                ))
            except Exception:
                pass

        t_end = time.perf_counter()
        await _emit_log("identificar_metrics", {
            "durations_ms": {
                "io_save": int((t_io_save - t0) * 1000),
                "embedding": int((t_embed - t_io_save) * 1000),
                "similarity": int((t_sim - t_embed) * 1000),
                "total": int((t_end - t0) * 1000)
            },
            "detector": algoritmo,
            "hit": True,
            "similitud": mejor_similitud,
            "usuario_id": usuario_id,
        })

        return {
            "mensaje": f"Bienvenid@ {usuario_nombre}",
            "id": usuario_id,
            "nombre": usuario_nombre,
            "usuario": usuario_handle,
            "userId": usuario_handle,
            "similitud": mejor_similitud
        }
    except Exception as e:
        try:
            await _emit_log("identificar_error", {"error": str(e)})
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Error al identificar rostro: {str(e)}")
