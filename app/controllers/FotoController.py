import cv2
import numpy as np
import os
from ..settings_biometria import settings

# from deepface import DeepFace

class FotoController:
    DIR_TEMP = 'temp'
    ANCHO_MIN = 100
    ALTO_MIN = 100
    UMBRAL = 15.0
    VAL_MAX = 250.0
    LIMIT_CLI = 1.8
    TAM_TILE_GRID = (8, 8)
    
    def calcularPesoCalidad(self, ruta_foto: str, umbral: float = UMBRAL, val_max: float = VAL_MAX) -> tuple:
        img = cv2.imread(ruta_foto)
        grises = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        varianza = cv2.Laplacian(grises, cv2.CV_64F).var()
    
        if(varianza < umbral): peso = 0.0
        elif(varianza > val_max): peso = 1.0
        else: peso = (varianza - umbral) / (val_max - umbral)

        return peso, varianza

    def cambiarColor(self, img: np.ndarray, color: int = cv2.COLOR_BGR2RGB) -> np.ndarray:
        return cv2.cvtColor(img, color)
    
    def aumentarResolucion(self, img: np.ndarray, factor: float = 2.0) -> np.ndarray:
        alto, ancho = img.shape[:2]
        nuevo_ancho = int(ancho * factor)
        nuevo_alto = int(alto * factor)
        imagen_ampliada = cv2.resize(img, (nuevo_ancho, nuevo_alto), interpolation=cv2.INTER_CUBIC)
        return imagen_ampliada
    
    def ajustarIluminacionCLAHE(self, ruta_foto: str) -> np.ndarray:
        img = cv2.imread(ruta_foto)
        if img is None:
            raise ValueError("No se pudo cargar la imagen.")
        else:
            # Convertir la imagen al espacio LAB
            lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
            l, a, b = cv2.split(lab)
            # Crear objeto CLAHE con parámetros ajustables
            clahe = cv2.createCLAHE(clipLimit=self.LIMIT_CLI, tileGridSize=self.TAM_TILE_GRID)
            cl = clahe.apply(l)
            # Fusionar el canal L mejorado con A y B originales
            lab_clahe = cv2.merge((cl, a, b))
            # Convertir la imagen de vuelta al espacio BGR
            img_output = cv2.cvtColor(lab_clahe, cv2.COLOR_LAB2BGR)
            return img_output
    
    def esImgBorrosa(self, img, umbral: float = UMBRAL) -> bool:
        grises = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        varianza = cv2.Laplacian(grises, cv2.CV_64F).var()
        
        return varianza < umbral

    def esValida(self, ruta_foto: str) -> bool:
        try:
            # Cargar la imagen usando OpenCV
            imagen = cv2.imread(ruta_foto)
            if imagen is None: return False
            # Validar resolución mínima
            h, w = imagen.shape[:2]
            if w < self.ANCHO_MIN or h < self.ALTO_MIN: return False
            # Validar si la imagen está borrosa
            if self.esImgBorrosa(imagen, umbral=self.UMBRAL): return False
            # Puedes usar extract_faces de DeepFace para mayor control
            # rostros = DeepFace.extract_faces(img_path=ruta_foto, detector_backend='opencv', enforce_detection=False)
            # if len(rostros) != 1: return False
            
            return True
        except Exception as e:
            return { 'error': f"{str(e)}" }