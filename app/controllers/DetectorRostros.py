from deepface import DeepFace
from .FotoController import FotoController
from .ArchivoController import ArchivoController
import numpy as np
import cv2

class DetectorRostros: 
    def __init__(self):
        self.fotoController = FotoController()
        self.archivoController = ArchivoController()
      
    def encontrarRostroMasGrande(self, rostros: list) -> tuple:
        rostro_mas_cercano = None
        max_area = 0
        mejor_area_data = None
        
        for rostro in rostros:
            facial_area = rostro.get('facial_area', {})
            
            x = facial_area.get('x', 0)
            y = facial_area.get('y', 0)
            w = facial_area.get('w', 0)
            h = facial_area.get('h', 0)
            area = w * h
            
            if area > max_area:
                max_area = area
                rostro_mas_cercano = rostro.get('face')
                mejor_area_data = (x, y, w, h)
            # else continuar buscando
        return rostro_mas_cercano, mejor_area_data
    
    def agregarMargen(self, mejor_area_data: tuple, img_mejorada_rgb: np.ndarray, margen = 0.2) -> np.ndarray:
        x, y, w, h = mejor_area_data
        x_pad = max(0, int(x - margen * w))
        y_pad = max(0, int(y - margen * h))
        x_end = min(img_mejorada_rgb.shape[1], int(x + w + margen * w))
        y_end = min(img_mejorada_rgb.shape[0], int(y + h + margen * h))
        return img_mejorada_rgb[y_pad:y_end, x_pad:x_end]
    
    def verificarTamaño(self, rostro: np.ndarray, min_dim: int = 112, dim: int = 112) -> np.ndarray:
        if rostro.shape[0] < min_dim or rostro.shape[1] < min_dim:
            factor = max(min_dim/rostro.shape[0], min_dim/rostro.shape[1])
            
            nuevo_ancho = int(rostro.shape[1] * factor)
            nuevo_alto = int(rostro.shape[0] * factor)
            
            rostro = cv2.resize(rostro, (nuevo_ancho, nuevo_alto), interpolation=cv2.INTER_CUBIC)
        # else el rostro es suficientemente grande
        
        rostro_procesado = cv2.resize(rostro, (dim, dim), interpolation=cv2.INTER_CUBIC)
        rostro_procesado = rostro_procesado.astype("uint8")
        return rostro_procesado
    
    def obtenerRostros(self, ruta_foto: str, algoritmo: str = "retinaface"):
         return DeepFace.extract_faces(
            ruta_foto, 
            detector_backend=algoritmo, 
            enforce_detection=False
        )
    
    async def obtenerRostroMasCercano(self, foto: np.ndarray, algoritmo: str = "retinaface", margen: float = 0.2, min_dim: int = 112, dim: int = 112) -> np.ndarray|dict:
        # Evitar I/O a disco: usar la imagen en memoria directamente
        try:
            from deepface import DeepFace
            rostros = DeepFace.extract_faces(
                img_path=foto,
                detector_backend=algoritmo,
                enforce_detection=False
            )
        except Exception:
            rostros = []
        
        if not rostros:
            return { 'error': "No se detectaron rostros en la imagen" }
        else:
            rostro_mas_cercano, mejor_area = self.encontrarRostroMasGrande(rostros)
            if rostro_mas_cercano is None or mejor_area is None:
                return { 'error': "No se pudo extraer el rostro más cercano" }
            else:
                foto_procesada = self.agregarMargen(mejor_area, foto, margen)
                foto_procesada = self.verificarTamaño(foto_procesada, min_dim, dim)
                return foto_procesada