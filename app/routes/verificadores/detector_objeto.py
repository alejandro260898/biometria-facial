# app/routes/verificadores/detector_objeto.py
from fastapi import APIRouter, File, UploadFile, HTTPException
from deepface import DeepFace
from ultralytics import YOLO
from PIL import Image, ImageEnhance
import numpy as np
import io, os
import cv2

router = APIRouter(tags=["Detector"])

# =============================================================================
# CARGA DE MODELOS
# =============================================================================
RUTA_ACTUAL = os.path.abspath(__file__)
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(RUTA_ACTUAL)))

# Modelos de lentes (claros y oscuros)
RUTA_MODELO_LENTES_CLAROS = os.path.join(BASE_DIR, "models", "detectores", "lentes.pt")
RUTA_MODELO_LENTES_OSCUROS = os.path.join(BASE_DIR, "models", "detectores", "lentes_oscuros.pt")

# Modelo de gorras (nuevo entrenado)
RUTA_MODELO_GORRAS = os.path.join(BASE_DIR, "models", "detectores", "gorras.pt")

# Modelo de mascarillas (nuevo entrenado)
RUTA_MODELO_MASCARILLA = os.path.join(BASE_DIR, "models", "detectores", "mascarilla.pt")

modelo_lentes_claros = YOLO(RUTA_MODELO_LENTES_CLAROS)
modelo_lentes_oscuros = YOLO(RUTA_MODELO_LENTES_OSCUROS)
modelo_gorras = YOLO(RUTA_MODELO_GORRAS)
modelo_mascarilla = YOLO(RUTA_MODELO_MASCARILLA)


# =============================================================================
# FUNCIONES AUXILIARES
# =============================================================================
def recortarRostroMasCercano(img_array: np.ndarray) -> np.ndarray:
    """
    Usa DeepFace para detectar rostros y devuelve el recorte del rostro
    más grande (más cercano a la cámara). Si no detecta rostro, devuelve
    la imagen original.
    """
    try:
        faces = DeepFace.extract_faces(
            img_path=img_array,
            detector_backend='retinaface',
            enforce_detection=False
        )
        
        if not faces or len(faces) == 0:
            return img_array
        
        # Encontrar el rostro más grande (más cercano)
        mejor_rostro = None
        max_area = 0
        
        for face in faces:
            facial_area = face.get('facial_area', {})
            w = facial_area.get('w', 0)
            h = facial_area.get('h', 0)
            area = w * h
            
            if area > max_area:
                max_area = area
                mejor_rostro = facial_area
        
        if mejor_rostro is None:
            return img_array
        
        # Recortar el rostro con un margen del 30% para incluir accesorios
        x = mejor_rostro.get('x', 0)
        y = mejor_rostro.get('y', 0)
        w = mejor_rostro.get('w', 0)
        h = mejor_rostro.get('h', 0)
        
        margen_x = int(w * 0.3)
        margen_y = int(h * 0.3)
        
        x1 = max(0, x - margen_x)
        y1 = max(0, y - margen_y)
        x2 = min(img_array.shape[1], x + w + margen_x)
        y2 = min(img_array.shape[0], y + h + margen_y)
        
        recorte = img_array[y1:y2, x1:x2]
        
        if recorte.size == 0:
            return img_array
        
        return recorte
        
    except Exception:
        return img_array


def mejorarIluminacion(img_pil: Image.Image) -> Image.Image:
    """Mejora ligera de brillo para mejor detección."""
    return ImageEnhance.Brightness(img_pil).enhance(1.3)


# =============================================================================
# FUNCIONES DE DETECCIÓN
# =============================================================================
def identificarLentes(img: Image.Image, umbral: float = 0.5) -> dict:
    """
    Detecta lentes combinando modelos de lentes claros y oscuros.
    Devuelve True si cualquiera de los dos detecta lentes.
    """
    # Detectar con modelo de lentes claros
    res_claros = modelo_lentes_claros(img, verbose=False)
    boxes_claros = res_claros[0].boxes
    max_conf_claros = 0.0
    
    if boxes_claros is not None and len(boxes_claros) > 0:
        confs = boxes_claros.conf.cpu().numpy()
        classes = boxes_claros.cls.cpu().numpy()
        for c, s in zip(classes, confs):
            if int(c) == 0 and float(s) > max_conf_claros:
                max_conf_claros = float(s)
    
    # Detectar con modelo de lentes oscuros
    res_oscuros = modelo_lentes_oscuros(img, verbose=False)
    boxes_oscuros = res_oscuros[0].boxes
    max_conf_oscuros = 0.0
    
    if boxes_oscuros is not None and len(boxes_oscuros) > 0:
        confs = boxes_oscuros.conf.cpu().numpy()
        classes = boxes_oscuros.cls.cpu().numpy()
        for c, s in zip(classes, confs):
            # Tomar cualquier clase detectada como lentes oscuros
            if float(s) > max_conf_oscuros:
                max_conf_oscuros = float(s)
    
    # Usar la mayor confianza entre ambos modelos
    max_conf = max(max_conf_claros, max_conf_oscuros)
    tipo_detectado = "claros" if max_conf_claros >= max_conf_oscuros else "oscuros"
    
    return {
        "tiene_lentes": max_conf >= umbral,
        "puntuacion": max_conf,
        "tipo": tipo_detectado if max_conf >= umbral else None,
        "puntuacion_claros": max_conf_claros,
        "puntuacion_oscuros": max_conf_oscuros
    }


def identificarGorra(img: Image.Image, umbral: float = 0.5) -> dict:
    """
    Detecta gorras/sombreros/gorros.
    Clases del modelo: ['0', 'Cap', 'ballcap', 'cap', 'glasses', 'hat', 'sunglasses']
    Clases de interés: 1 (Cap), 2 (ballcap), 3 (cap), 5 (hat)
    """
    res = modelo_gorras(img, verbose=False)
    boxes = res[0].boxes
    
    if boxes is None or len(boxes) == 0:
        return {"tiene_gorra": False, "puntuacion": 0.0}
    
    confs = boxes.conf.cpu().numpy()
    classes = boxes.cls.cpu().numpy()
    max_conf_gorra = 0.0
    
    # Clases que representan gorras/sombreros: 1, 2, 3, 5
    clases_gorra = {1, 2, 3, 5}
    
    for c, s in zip(classes, confs):
        if int(c) in clases_gorra and float(s) > max_conf_gorra:
            max_conf_gorra = float(s)
    
    return {
        "tiene_gorra": max_conf_gorra >= umbral,
        "puntuacion": max_conf_gorra
    }


def identificarMascarilla(img: Image.Image, umbral: float = 0.5) -> dict:
    """
    Detecta mascarillas/cubrebocas.
    Clases del modelo: ['mask', 'no_mask', 'people-tdKX']
    Clase de interés: 0 (mask)
    """
    res = modelo_mascarilla(img, verbose=False)
    boxes = res[0].boxes
    
    if boxes is None or len(boxes) == 0:
        return {"tiene_mascarilla": False, "puntuacion": 0.0}
    
    confs = boxes.conf.cpu().numpy()
    classes = boxes.cls.cpu().numpy()
    max_conf_mascarilla = 0.0
    
    for c, s in zip(classes, confs):
        # 0 = "mask"
        if int(c) == 0 and float(s) > max_conf_mascarilla:
            max_conf_mascarilla = float(s)
    
    return {
        "tiene_mascarilla": max_conf_mascarilla >= umbral,
        "puntuacion": max_conf_mascarilla
    }


# =============================================================================
# ENDPOINT PRINCIPAL
# =============================================================================
@router.post("/detectar-accesorios")
async def detectar_accesorios(
    umbral_lentes: float = 0.5,
    umbral_gorra: float = 0.7,
    umbral_mascarilla: float = 0.7,
    file: UploadFile = File(...),
):
    """
    Detecta accesorios faciales (lentes, gorra, mascarilla) en una imagen.
    
    Primero recorta el rostro más cercano usando DeepFace para evitar
    detectar accesorios en personas del fondo u objetos.
    
    Args:
        umbral_lentes: Umbral de confianza para lentes (default: 0.42)
        umbral_gorra: Umbral de confianza para gorras (default: 0.5)
        umbral_mascarilla: Umbral de confianza para mascarillas (default: 0.5)
        file: Imagen del usuario (selfie)
    
    Returns:
        JSON con detección de cada accesorio y flag general
    """
    try:
        # Leer bytes del archivo recibido
        contenido = await file.read()
        
        # Convertir a imagen PIL y numpy array
        img_pil = Image.open(io.BytesIO(contenido)).convert("RGB")
        img_array = np.array(img_pil)
        
        # Recortar el rostro más cercano para evitar falsos positivos del fondo
        rostro_recortado = recortarRostroMasCercano(img_array)
        
        # Convertir el recorte a PIL y mejorar iluminación
        img_rostro = Image.fromarray(rostro_recortado)
        img_rostro = mejorarIluminacion(img_rostro)
        
        # Detectar accesorios en el rostro recortado
        info_lentes = identificarLentes(img_rostro, umbral_lentes)
        info_gorra = identificarGorra(img_rostro, umbral_gorra)
        info_mascarilla = identificarMascarilla(img_rostro, umbral_mascarilla)
        
        tiene_accesorios = (
            info_lentes["tiene_lentes"] or 
            info_gorra["tiene_gorra"] or 
            info_mascarilla["tiene_mascarilla"]
        )
        
        return {
            "lentes": info_lentes,
            "gorra": info_gorra,
            "mascarilla": info_mascarilla,
            "tiene_accesorios": tiene_accesorios
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
