import os
import shutil
import uuid
import cv2
import numpy as np
from fastapi import File, UploadFile

class ArchivoController:
    def __init__(self):
        self.DIR_TEMP = 'temp'
        os.makedirs(self.DIR_TEMP, exist_ok=True)

    def guardar(self, archivo: UploadFile = File(...)) -> str:
        ruta_archivo = os.path.join(self.DIR_TEMP, archivo.filename)
        with open(ruta_archivo, "wb") as buffer:
            shutil.copyfileobj(archivo.file, buffer)
        return ruta_archivo
    
    def guardarImagenCV2(self, img_cv2: np.ndarray) -> str:
        archivo_temp = os.path.join(self.DIR_TEMP, f"temp_{uuid.uuid4().hex}.jpg")
        cv2.imwrite(archivo_temp, cv2.cvtColor(img_cv2, cv2.COLOR_RGB2BGR))
        return archivo_temp
    
    def eliminar(self, ruta: str) -> None:
        os.remove(ruta)