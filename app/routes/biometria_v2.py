from fastapi import APIRouter, File, UploadFile, HTTPException, Header
from typing import List, Optional, Tuple
import asyncio
import numpy as np
import time
import os
import httpx
from datetime import datetime
import uuid
import asyncpg

from ..services.biometria_db import (
    ErrorPersistenciaBiometria,
    guardar_biometria,
    obtener_biometrias,
    convertir_embedding,
    guardar_metrica,
)
from ..controllers.ArchivoController import ArchivoController
from ..controllers.FotoController import FotoController
from ..settings_biometria import settings
from ..media.media_controller import guardar_imagen


router = APIRouter()


# Control de concurrencia local
sem = asyncio.Semaphore(settings.MAX_WORKERS)
_cache_lock = asyncio.Lock()  # Lock para proteger la carga de la caché


# Telemetría
LOG_WEBHOOK_URL = os.getenv("LOG_WEBHOOK_URL", "")


async def _emit_log(event: str, payload: dict):
    try:
        if LOG_WEBHOOK_URL:
            async with httpx.AsyncClient() as client:
                await client.post(LOG_WEBHOOK_URL, json={"event": event, **payload}, timeout=2)
    except Exception:
        pass


# Cache/Índice en memoria (por proceso)
_cache = {
    "data": [],
    "vectors": None,
    "vectors_norm": None,
    "ids": [],
    "nombres": [],
    "usuarios": [],
    "counts": [],
    "fetched": False,
}


def _l2_normalize(mat: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(mat, axis=1, keepdims=True) + 1e-8
    return mat / norms


async def _load_base_embeddings_if_needed(force: bool = False):
    # Usar un lock para prevenir "thundering herd" o race conditions al cargar/actualizar la caché.
    # Solo una corutina podrá ejecutar este bloque a la vez.
    async with _cache_lock:
        if _cache["fetched"] and not force:
            return

        respuesta = await obtener_biometrias()
        base_raw = respuesta.get("data", []) if "error" not in respuesta else []
        data = []
        ids, nombres, usuarios, counts, vectors_list = [], [], [], [], []
        for u in base_raw:
            try:
                vec = convertir_embedding(u["biometria"])
                if not vec: continue

                bid = str(u["id"])
                uid = str(u.get("userId") or u.get("usuario") or "")
                data.append((bid, u["nombre"], uid, vec, int(u.get("count", 1))))
                ids.append(bid)
                nombres.append(u["nombre"])
                usuarios.append(uid)
                counts.append(int(u.get("count", 1)))
                vectors_list.append(vec)
            except Exception:
                continue

        if vectors_list:
            vectors = np.vstack([np.asarray(v, dtype=np.float32) for v in vectors_list])
            vectors_norm = _l2_normalize(vectors)
        else:
            vectors = None
            vectors_norm = None

        
        _cache.update({
            "data": data,
            "vectors": vectors,
            "vectors_norm": vectors_norm,
            "ids": ids,
            "nombres": nombres,
            "usuarios": usuarios,
            "counts": counts,
            "fetched": True,
        })


def _similarities_cosine(vectors_norm: np.ndarray, query_vec: np.ndarray) -> np.ndarray:
    q = query_vec.reshape(1, -1)
    q_norm = q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-8)
    return (vectors_norm @ q_norm.T).flatten()


def _select_top2(simils: np.ndarray) -> Tuple[int, float, Optional[float]]:
    if simils.size == 0:
        return -1, 0.0, None
    idx_sorted = np.argsort(-simils)
    idx1 = int(idx_sorted[0])
    s1 = float(simils[idx1])
    s2 = float(simils[idx_sorted[1]]) if simils.size > 1 else None
    return idx1, s1, s2


# Pre-carga opcional en import
_warmup_task_started = False


def _start_warmup_task(loop: asyncio.AbstractEventLoop):
    global _warmup_task_started
    if settings.WARMUP_INDEX and not _warmup_task_started:
        _warmup_task_started = True
        # La carga inicial también debe estar protegida por el lock.
        loop.create_task(_load_base_embeddings_if_needed(force=True))


archivoController = ArchivoController()
fotoController = FotoController()


def _check_quality(face_img: np.ndarray, blur_limit: float, brightness_min: int, brightness_max: int) -> Tuple[float, float, bool]:
    import cv2
    gray = cv2.cvtColor(face_img, cv2.COLOR_BGR2GRAY)
    var_blur = cv2.Laplacian(gray, cv2.CV_64F).var()
    lab = cv2.cvtColor(face_img, cv2.COLOR_BGR2LAB)
    l, _, _ = cv2.split(lab)
    mean_l = float(np.mean(l))
    ok = (var_blur >= blur_limit) and (brightness_min <= mean_l <= brightness_max)
    # score simple: normalizar blur a [0,1] con umbral de referencia 250
    score = max(0.0, min(1.0, (var_blur - blur_limit) / max(1.0, 250.0 - blur_limit)))
    return score, var_blur, ok


def _extract_aligned_face_and_embed_sync(img_path: str, detector_backend: str, model_name: str, min_face: int):
    # Bloqueante: se usa dentro de run_in_executor
    from deepface import DeepFace
    import cv2
    import numpy as np
    meta = {"detector": detector_backend, "model": model_name}
    try:
        faces = DeepFace.extract_faces(img_path=img_path, detector_backend=detector_backend, enforce_detection=False, align=True, anti_spoofing=True)
    except Exception as e:
        return None, None, None, {**meta, "reason": "extract_error", "exc": str(e)}
    if not faces:
        return None, None, None, {**meta, "reason": "no_face"}
    # Seleccionar rostro mayor
    best_face = None
    best_area = -1
    best_area_box = None
    for f in faces:
        fa = f.get("facial_area") or {}
        w = fa.get("w", 0)
        h = fa.get("h", 0)
        area = w * h
        if area > best_area:
            best_area = area
            best_face = f.get("face")
            best_area_box = fa
    if best_face is None:
        return None, None, None, {**meta, "reason": "no_best_face"}
    face_img = best_face
    # Normalizar a uint8 para compatibilidad con OpenCV
    try:
        arr = np.asarray(face_img)
        if arr.dtype != np.uint8:
            maxv = float(arr.max()) if arr.size else 255.0
            if maxv <= 1.0:
                arr = (arr * 255.0).clip(0, 255).astype("uint8")
            else:
                arr = arr.clip(0, 255).astype("uint8")
        face_img = arr
    except Exception:
        pass

    # Copia del rostro original para evaluar calidad ANTES del preprocesamiento
    # (bilateralFilter reduce varianza Laplaciana y provoca falsos rechazos)
    face_raw = np.copy(face_img)
    
    # Mejoras de calidad de imagen
    try:
        # 1. Mejora de contraste con CLAHE
        lab = cv2.cvtColor(face_img, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        l = clahe.apply(l)
        face_img = cv2.merge([l, a, b])
        face_img = cv2.cvtColor(face_img, cv2.COLOR_LAB2BGR)
        
        # 2. Filtrado de ruido bilateral
        face_img = cv2.bilateralFilter(face_img, 9, 75, 75)
        
        # 3. Normalización de iluminación
        face_img = cv2.normalize(face_img, None, 0, 255, cv2.NORM_MINMAX)
        
    except Exception:
        pass  # Si falla el preprocesamiento, continuar con imagen original
    if face_img.shape[0] < min_face or face_img.shape[1] < min_face:
        scale = max(min_face / face_img.shape[0], min_face / face_img.shape[1])
        new_w = int(face_img.shape[1] * scale)
        new_h = int(face_img.shape[0] * scale)
        face_img = cv2.resize(face_img, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
    try:
        emb = DeepFace.represent(img_path=face_img, model_name=model_name, detector_backend='skip', enforce_detection=False)[0]["embedding"]
        return emb, face_img, face_raw, {**meta, "facial_area": best_area_box}
    except Exception as e:
        return None, None, None, {**meta, "reason": "represent_error", "exc": str(e)}


async def _extract_aligned_face_and_embed(img_path: str, detector_backend: str, model_name: str, min_face: int) -> Tuple[Optional[list], Optional[object], Optional[object], dict]:
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, _extract_aligned_face_and_embed_sync, img_path, detector_backend, model_name, min_face)


@router.post("/biometria/facial/registrar_v2")
async def registrar_v2(
    fotos: List[UploadFile] = File(..., description="Imágenes del rostro en diferentes ángulos (5 recomendadas)"),
    id: Optional[str] = None,
    user_id: str = "",
    nombre: str = "",
    perfil: Optional[str] = "registro",
    detector: Optional[str] = settings.PROFILES.get("registro", {}).get("detector", settings.DETECTOR_BACKEND),
    modelo: Optional[str] = settings.MODEL_NAME,
    client_id: Optional[str] = None,
    device_model: Optional[str] = None,
    app_version: Optional[str] = None,
    debug_save_image: bool = True,
):
    loop = asyncio.get_event_loop()
    _start_warmup_task(loop)
    correlation_id = f"c_{uuid.uuid4().hex[:10]}"
    event_id = f"evt_{uuid.uuid4().hex[:8]}"
    t0 = time.perf_counter()
    try:
        pf = (perfil or settings.DEFAULT_PROFILE).lower()
        pconf = settings.PROFILES.get(pf, settings.PROFILES["registro"])  # default registro si no existe
        backend = (detector or pconf["detector"]) or settings.DETECTOR_BACKEND
        model = (modelo or settings.MODEL_NAME)

        embeddings = []
        pesos_calidad = []
        errores = []
        faces_detected = 0

        async def procesar(f: UploadFile):
            ruta = archivoController.guardar(f)
            if(debug_save_image): saved_image_ref = await guardar_imagen(ruta)
            try:
                async with sem:
                    emb, face_img, face_raw, meta = await _extract_aligned_face_and_embed(
                        img_path=ruta,
                        detector_backend=backend,
                        model_name=model,
                        min_face=int(pconf["min_face"]),
                    )
                if emb is None:
                    return None, 0.0, meta
                nonlocal faces_detected
                faces_detected += 1
                score, blur_v, ok = _check_quality(face_raw, pconf["blur_limit"], settings.BRIGHTNESS_MIN, settings.BRIGHTNESS_MAX)
                if score < pconf["quality_min"] or not ok:
                    return None, score, {**meta, "reason": "low_quality", "blur": blur_v, "score": score}
                return emb, score, meta
            finally:
                archivoController.eliminar(ruta)

        results = await asyncio.gather(*(procesar(f) for f in fotos))
        for emb, score, meta in results:
            if emb is None:
                errores.append(meta)
            else:
                embeddings.append(emb)
                pesos_calidad.append(score)

        if not embeddings:
            # persistir evento con estado fail
            await guardar_metrica(
                event_type="registro",
                correlation_id=correlation_id,
                payload={
                    "faces_detected": faces_detected,
                    "faces_valid": 0,
                    "embedding_created": False,
                    "quality_scores": pesos_calidad,
                    "enrollment_status": "fail",
                    "errors": errores,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            raise HTTPException(status_code=400, detail={"mensaje": "No se obtuvieron embeddings válidos", "errores": errores})

        # promedio ponderado
        emb_arr = np.array(embeddings, dtype=np.float32)
        w = np.array(pesos_calidad, dtype=np.float32)
        w = w / (w.sum() + 1e-8)
        centroide = (emb_arr * w[:, None]).sum(axis=0).tolist()
        count = len(embeddings)

        if not user_id:
            raise HTTPException(status_code=400, detail={"mensaje": "user_id (UUID) es requerido para registrar biometría"})
        id_biometria_presente = bool(id)
        try:
            await guardar_biometria(id=id, nombre=nombre, user_id=user_id, embedding=centroide, count=count)
        except asyncpg.exceptions.ForeignKeyViolationError as exc_pg:
            await guardar_metrica(
                event_type="registro",
                correlation_id=correlation_id,
                payload={
                    "error": str(exc_pg),
                    "enrollment_status": "fail",
                    "persistencia": "foreign_key",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            raise HTTPException(
                status_code=400,
                detail={
                    "mensaje": "No se pudo registrar la biometría: referencia inválida en base de datos (p. ej. user_id inexistente).",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                    "error_postgresql": str(exc_pg),
                },
            )
        except asyncpg.exceptions.UniqueViolationError as exc_pg:
            await guardar_metrica(
                event_type="registro",
                correlation_id=correlation_id,
                payload={
                    "error": str(exc_pg),
                    "enrollment_status": "fail",
                    "persistencia": "unique_violation",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            raise HTTPException(
                status_code=400,
                detail={
                    "mensaje": "No se pudo registrar la biometría: conflicto con un registro existente.",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                    "error_postgresql": str(exc_pg),
                },
            )
        except ErrorPersistenciaBiometria as exc_dom:
            await guardar_metrica(
                event_type="registro",
                correlation_id=correlation_id,
                payload={
                    "error": str(exc_dom),
                    "enrollment_status": "fail",
                    "persistencia": "logica_aplicacion",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            raise HTTPException(
                status_code=400,
                detail={
                    "mensaje": str(exc_dom),
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                },
            )
        except asyncpg.exceptions.PostgresError as exc_pg:
            await guardar_metrica(
                event_type="registro",
                correlation_id=correlation_id,
                payload={
                    "error": str(exc_pg),
                    "enrollment_status": "fail",
                    "persistencia": "postgres",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            raise HTTPException(
                status_code=500,
                detail={
                    "mensaje": "No se pudo guardar la biometría en base de datos.",
                    "user_id": user_id,
                    "id_biometria_presente": id_biometria_presente,
                    "error_postgresql": str(exc_pg),
                },
            )

        # invalidar y recargar índice opcionalmente
        await _load_base_embeddings_if_needed(force=True)

        t_end = time.perf_counter()
        # Persistir métricas reales
        await guardar_metrica(
            event_type="registro",
            correlation_id=correlation_id,
            payload={
                "faces_detected": faces_detected,
                "faces_valid": len(embeddings),
                "embedding_created": True,
                "quality_scores": pesos_calidad,
                "latency_ms_total": int((t_end - t0) * 1000),
                "enrollment_status": "success",
                "event_id": event_id,
            },
            client_id=client_id,
            device_model=device_model,
            app_version=app_version,
        )

        # Respuesta base (retrocompatible)
        resp = {
            "mensaje": "Registro exitoso",
            "total_embeddings_validados": len(embeddings),
            "errores": errores,
            "faces_detected": faces_detected,
            "faces_valid": len(embeddings),
            "embedding_created": True,
            "correlation_id": correlation_id,
            "event_id": event_id,
        }
        return resp

    except HTTPException:
        raise
    except Exception as e:
        await guardar_metrica(
            event_type="registro",
            correlation_id=correlation_id,
            payload={"error": str(e), "enrollment_status": "fail"},
            client_id=client_id,
            device_model=device_model,
            app_version=app_version,
        )
        raise HTTPException(status_code=500, detail=f"Error al registrar_v2: {str(e)}")


@router.post("/biometria/facial/identificar_v2")
async def identificar_v2(
    foto: UploadFile = File(..., description="Imagen del rostro a identificar"),
    umbral: Optional[float] = None,
    delta_min: Optional[float] = None,
    perfil: Optional[str] = "acceso",
    detector: Optional[str] = settings.PROFILES.get("acceso", {}).get("detector", settings.DETECTOR_BACKEND),
    modelo: Optional[str] = settings.MODEL_NAME,
    client_id: Optional[str] = None,
    device_model: Optional[str] = None,
    app_version: Optional[str] = None,
    debug_save_image: bool = True,
):
    loop = asyncio.get_event_loop()
    _start_warmup_task(loop)
    await _load_base_embeddings_if_needed(force=False)
    correlation_id = f"c_{uuid.uuid4().hex[:10]}"
    event_id = f"evt_{uuid.uuid4().hex[:8]}"

    try:
        pf = (perfil or settings.DEFAULT_PROFILE).lower()
        pconf = settings.PROFILES.get(pf, settings.PROFILES["acceso"])  # acceso por defecto
        backend = (detector or pconf["detector"]) or settings.DETECTOR_BACKEND
        model = (modelo or settings.MODEL_NAME)
        thr = settings.THRESHOLD if umbral is None else float(umbral)
        dmin = settings.TOP2_DELTA_MIN if delta_min is None else float(delta_min)
        saved_image_ref = None
        
        if len(_cache["data"]) == 0:
            # No hay registros
            await guardar_metrica(
                event_type="identificar",
                correlation_id=correlation_id,
                payload={
                    "decision": "unknown",
                    "reason": "No existen registros",
                    "gallery_size": 0,
                    "event_id": event_id,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            return {
                "mensaje": "Rostro no reconocido",
                "decision": "unknown",
                "reason": "No existen registros",
                "gallery_size": 0,
                "correlation_id": correlation_id,
                "event_id": event_id,
                "threshold_used": thr,
            }
        
        archivo_path = ArchivoController().guardar(foto)
        if(debug_save_image): saved_image_ref = await guardar_imagen(archivo_path, "acceso")
        t0 = time.perf_counter()
        try:
            async with sem:
                emb, _, _, meta = await _extract_aligned_face_and_embed(
                    img_path=archivo_path,
                    detector_backend=backend,
                    model_name=model,
                    min_face=int(pconf["min_face"]),
                )
        finally:
            ArchivoController().eliminar(archivo_path)
        t_embed = time.perf_counter()

        if emb is None:
            await _emit_log("identificar_v2_error", {"error": meta})
            await guardar_metrica(
                event_type="identificar",
                correlation_id=correlation_id,
                payload={
                    "decision": "reject",
                    "reason": "No se encontró rostro",
                    "event_id": event_id,
                },
                client_id=client_id,
                device_model=device_model,
                app_version=app_version,
            )
            return {
                "mensaje": "No se encontró rostro",
                "decision": "reject",
                "reason": "no_face_detected",
                "correlation_id": correlation_id,
                "event_id": event_id,
                "threshold_used": thr,
                "image_ref": saved_image_ref,
            }

        vec = np.array(emb, dtype=np.float32).reshape(1, -1)
        vectors_norm = _cache["vectors_norm"]
        sims = _similarities_cosine(vectors_norm, vec)
        idx, s1, s2 = _select_top2(sims)
        t_sim = time.perf_counter()

        # score_margin: sólo si existe s2
        score_margin = (s1 - s2) if (s2 is not None) else None
        accepted = (s1 >= thr) and ((score_margin is None) or (score_margin >= dmin))
        base_size = len(_cache["ids"]) if _cache["ids"] else 0

        # Logging de métricas (mantener compatibilidad con webhook existente)
        await _emit_log("identificar_v2_metrics", {
            "durations_ms": {
                "embedding": int((t_embed - t0) * 1000),
                "similarity": int((t_sim - t_embed) * 1000),
                "total": int((t_sim - t0) * 1000),
            },
            "detector": backend,
            "model": model,
            "metric": settings.DISTANCE_METRIC,
            "threshold": thr,
            "delta_min": dmin,
            "base_size": base_size,
            "sim_top1": s1,
            "sim_top2": s2 if s2 is not None else None,
            "accepted": accepted,
            "correlation_id": correlation_id,
            "image_ref": saved_image_ref,
        })

        # Acceptance percent (similitud por defecto)
        if settings.DISTANCE_METRIC == "cosine" or settings.SCORE_NORMALIZATION_TYPE == "similarity":
            acceptance_percent = round(max(0.0, min(1.0, s1)) * 100.0, 2)
        else:
            acceptance_percent = round(max(0.0, min(1.0, (thr - s1) / max(thr, 1e-8))) * 100.0, 2)

        latency_total = int((t_sim - t0) * 1000)
        latency_embed = int((t_embed - t0) * 1000)
        latency_search = int((t_sim - t_embed) * 1000)
        latency_detect = None  # No medido separadamente en este flujo

        decision = "accept" if accepted else "reject"
        reason = None if accepted else ("below_threshold" if s1 < thr else ("low_margin" if (score_margin is not None and score_margin < dmin) else None))

        # Usuario reconocido exitosamente
        user_id = _cache["ids"][idx]
        user_nombre = _cache["nombres"][idx]
        user_handle = _cache["usuarios"][idx]

        # Persistir evento con payload completo
        await guardar_metrica(
            event_type="identificar",
            correlation_id=correlation_id,
            payload={
                "event_id": event_id,
                "top1_user_id": user_id if decision == "accept" else None,
                "top1_score_raw": s1,
                "top2_score_raw": s2 if s2 is not None else None,
                "score_margin": score_margin if score_margin is not None else None,
                "threshold_used": thr,
                "decision": decision,
                "acceptance_percent": acceptance_percent,
                "faces_detected": 1 if emb is not None else 0,
                "gallery_size": base_size,
                "latency_ms_total": latency_total,
                "latency_ms_detect": latency_detect,
                "latency_ms_embed": latency_embed,
                "latency_ms_search": latency_search,
                "reason": reason,
                "image_ref": saved_image_ref,
            },
            client_id=client_id,
            device_model=device_model,
            app_version=app_version,
        )

        # Respuesta (retrocompatible + enriquecida mínima)
        resp = {
            "mensaje": f"Bienvenid@ {user_nombre}" if decision == "accept" else "Rostro no reconocido",
            "id": user_id if decision == "accept" else None,
            "nombre": user_nombre if decision == "accept" else None,
            "usuario": user_handle if decision == "accept" else None,
            "similitud": s1,
            "delta": score_margin if score_margin is not None else None,
            "top1_user_id": user_id if decision == "accept" else None,
            "top1_score_raw": s1,
            "top2_score_raw": s2 if s2 is not None else None,
            "score_margin": score_margin if score_margin is not None else None,
            "threshold_used": thr,
            "decision": decision,
            "acceptance_percent": acceptance_percent,
            "faces_detected": 1 if emb is not None else 0,
            "gallery_size": base_size,
            "latency_ms_total": latency_total,
            "latency_ms_detect": latency_detect,
            "latency_ms_embed": latency_embed,
            "latency_ms_search": latency_search,
            "reason": reason,
            "correlation_id": correlation_id,
            "event_id": event_id,
            "image_saved": (saved_image_ref is not None),
            "image_ref": saved_image_ref,
        }

        # explain_short
        if decision == "accept":
            resp["explain_short"] = f"Top1 supera umbral por {(s1 - thr):.2f}"
        else:
            if reason == "below_threshold":
                resp["explain_short"] = f"Top1 por debajo del umbral por {(thr - s1):.2f}"
            elif reason == "low_margin":
                resp["explain_short"] = f"Margen top1-top2 insuficiente ({score_margin:.2f} < {dmin:.2f})"

        return resp

    except HTTPException:
        raise
    except Exception as e:
        await guardar_metrica(
            event_type="identificar",
            correlation_id=correlation_id,
            payload={"error": str(e), "decision": "unknown", "event_id": event_id},
            client_id=client_id,
            device_model=device_model,
            app_version=app_version,
        )
        raise HTTPException(status_code=500, detail=f"Error en identificar_v2: {str(e)}")


@router.post("/biometria/facial/test_metric")
async def test_metric_insertion(
    event_type: str = "test_event",
    correlation_id: str = None,
    client_id: str = "test_client",
    device_model: str = "test_device",
    app_version: str = "1.0.0"
):
    """Endpoint de prueba para verificar inserción de métricas en EurekaAcLog."""
    try:
        # Generar correlation_id si no se proporciona
        if not correlation_id:
            import uuid
            correlation_id = f"test-{uuid.uuid4().hex[:8]}"
        
        # Payload de prueba
        payload = {
            "test": True,
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "faces_detected": 1,
            "latency_ms": 500,
            "status": "test_success"
        }
        
        # Guardar métrica usando la función existente
        from ..services.biometria_db import guardar_metrica
        result = await guardar_metrica(
            event_type=event_type,
            correlation_id=correlation_id,
            payload=payload,
            client_id=client_id,
            device_model=device_model,
            app_version=app_version
        )
        
        if "error" in result:
            raise HTTPException(status_code=500, detail=f"Error guardando métrica: {result['error']}")
        
        return {
            "mensaje": "Métrica de prueba guardada exitosamente",
            "id": result.get("id"),
            "correlation_id": correlation_id,
            "event_type": event_type,
            "payload": payload,
            "client_id": client_id,
            "device_model": device_model,
            "app_version": app_version
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error en test_metric: {str(e)}")


@router.get("/biometria/facial/metrics", tags=["Metricas"])
async def get_metrics(
    limit: int = 100,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    client_id: Optional[str] = None,
    event_type: Optional[str] = None,
    decision: Optional[str] = None
):
    """
    Endpoint para obtener métricas de eventos de biometría con filtros.
    Ideal para alimentar dashboards de observabilidad.
    """
    try:
        from ..services.biometria_db import obtener_metricas
        
        filters = {
            "date_from": date_from,
            "date_to": date_to,
            "client_id": client_id,
            "event_type": event_type,
            "decision": decision
        }
        # Eliminar filtros nulos para no enviarlos a la capa de servicio
        active_filters = {k: v for k, v in filters.items() if v is not None}
        
        result = await obtener_metricas(limit=limit, filters=active_filters)
        
        if "error" in result:
            raise HTTPException(status_code=500, detail=f"Error obteniendo métricas: {result['error']}")
        
        metrics = result.get("data", [])
        
        return {
            "mensaje": f"Obtenidas {len(metrics)} métricas",
            "total": len(metrics),
            "filters_used": active_filters,
            "metrics": metrics
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error obteniendo métricas: {str(e)}")


