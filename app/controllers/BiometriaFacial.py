import cv2
import io
import os
import numpy as np
from PIL import Image
from deepface import DeepFace
from fastapi import UploadFile
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.ensemble import IsolationForest
from .DetectorRostros import DetectorRostros

class BiometriaFacial(DetectorRostros):
    ARC_FACE = 'ArcFace'
    VGG_FACE = 'VGG-Face' 
    FACE_NET = 'Facenet'
    FACE_NET_512 = 'Facenet512' 
    OPEN_FACE = 'OpenFace'
    DEEP_FACE = 'DeepFace'
    DEEP_ID = 'DeepID' 
    D_LIB = 'Dlib'
    S_FACE = 'SFace'
    GHOST_FACE_NET = 'GhostFaceNet'
       
    BACKENDS = [
        'opencv', #0 
        'ssd', #1
        'dlib', #2
        'mtcnn', #3
        'fastmtcnn', #4
        'retinaface', #5
        'mediapipe', #6
        'yolov8', #7
        'yolov11s', #8
        'yolov11n', #9
        'yolov11m', #10
        'yunet', #11
        'centerface', #12
    ]
    
    METRICAS = [
        "cosine", #0
        "euclidean", #1 
        "euclidean_l2" #2
    ]
    
    MODOS_ALINEACION = [True, False]
    
    def __init__(self):
        super().__init__()
        # Permitir selección del modelo de embedding vía env
        allowed_models = {
            self.ARC_FACE,
            self.VGG_FACE,
            self.FACE_NET,
            self.FACE_NET_512,
            self.OPEN_FACE,
            self.DEEP_FACE,
            self.DEEP_ID,
            self.D_LIB,
            self.S_FACE,
            self.GHOST_FACE_NET,
        }
        env_model = os.getenv("EMBEDDING_MODEL", self.ARC_FACE)
        self.DEFAULT_MODEL = env_model if env_model in allowed_models else self.ARC_FACE
        
    async def convertirFormatoNumPy(self, foto: UploadFile):
        contenido = await foto.read()
        return cv2.imdecode(np.frombuffer(contenido, np.uint8), cv2.IMREAD_COLOR)
    
    async def convertirOpenCV(self, foto: UploadFile):
        contenido = await foto.read()
        image = Image.open(io.BytesIO(contenido))
        return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR) 

    async def comparar(self, foto_1: UploadFile, foto_2: UploadFile, nom_modelo: str = ARC_FACE):
        try:
            foto1 = await self.convertirFormatoNumPy(foto_1)
            foto2 = await self.convertirFormatoNumPy(foto_2)
            res = DeepFace.verify(foto1, foto2, model_name=nom_modelo, enforce_detection=False)            
            return res
        except Exception as e:
            return { 'res': f"ERROR: {str(e)}" }
        
    async def analizar(self, foto: UploadFile, acciones_analizar: list = []):
        try:
            foto_contenido = await self.convertirOpenCV(foto)
            res = DeepFace.analyze(foto_contenido, actions=acciones_analizar, enforce_detection=False, detector_backend=self.BACKENDS[0])
            return res
        except Exception as e:
            return { 'res': f"ERROR: {str(e)}" }
    
    async def convertirEmbedding(self, foto: str, nom_modelo: str | None = None, algoritmo: str = BACKENDS[11]):
        try:
            if self.fotoController.esValida(foto):
                img_mejorada = self.fotoController.ajustarIluminacionCLAHE(foto)
                img_mejorada = self.fotoController.cambiarColor(img_mejorada)
                # img_mejorada = self.fotoController.aumentarResolucion(img_mejorada, 2.5)
                
                foto_procesada = await self.obtenerRostroMasCercano(img_mejorada, algoritmo, margen=0.25, min_dim=150, dim=150)

                if 'error' in foto_procesada:
                    return { 'error': foto_procesada['error'] }
                else:
                    model_name = nom_modelo if nom_modelo else self.DEFAULT_MODEL
                    # Ya recortamos/alineamos el rostro previamente; evitamos segunda detección
                    representacion = DeepFace.represent(
                        foto_procesada,
                        model_name=model_name,
                        detector_backend='skip',
                        enforce_detection=False
                    )[0]["embedding"]
                    return representacion
            else:
                return { 'error': "La foto no es válida por: (Es borrosa, falta de calidad, o no es un rostro)" }
        except Exception as e:
            return { 'error': f"{str(e)}" }
    
    def calcularPromedioPonderado(self, embeddings, pesos):
        embeddings = np.array(embeddings)
        pesos = np.array(pesos)
        
        return np.average(embeddings, axis=0, weights=pesos).tolist()
    
    def detectarOutliers(self, embeddings):
        clf = IsolationForest(contamination=0.1)  # Ajusta el parámetro 'contamination'
        clf.fit(embeddings)
        outliers = clf.predict(embeddings)  # Devuelve 1 para normal y -1 para outlier
        embeddings_filtrados = embeddings[outliers == 1]
        return embeddings_filtrados.tolist()

    def actualizarEmbedding(embedding_antiguo, nuevo_embedding, n):
        embedding_antiguo = np.array(embedding_antiguo)
        nuevo_embedding = np.array(nuevo_embedding)
        embedding_actualizado = (embedding_antiguo * n + nuevo_embedding) / (n + 1)
        
        return embedding_actualizado.tolist(), n + 1
        
    def comparar(self, embedding_1, embedding_2):
        try:
            embedding_1 = np.array(embedding_1).reshape(1, -1)
            embedding_2 = np.array(embedding_2).reshape(1, -1)
            return cosine_similarity(embedding_1, embedding_2)[0][0]
        except Exception as e:
            return { 'res': f"ERROR: {str(e)}" }