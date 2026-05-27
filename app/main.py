from typing import Union
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from .settings_biometria import settings
from .controllers.BiometriaFacial import BiometriaFacial
from .controllers.ArchivoController import ArchivoController
from .controllers.FotoController import FotoController
from .services.biometria_db import guardar_biometria, obtener_biometrias, convertir_embedding
from .routes.biometria import router as biometria_router
try:
    from .routes.biometria_v2 import router as biometria_v2_router
except Exception:
    biometria_v2_router = None
from .routes.cronjob import router as cronjob_router
from .routes.infra_estatus import estatus_router
from .routes.boost_hour import router as boost_router
from .routes.infra_eliminar_todo import router as infra_eliminar_todo_router
from .media.media_controller import router as media_controller
from .routes.notificaciones.notificaciones import router as notificaciones_router
from .services.firebase_manager import inicializar_todos_los_proyectos
try:
    from .routes.metrics import router as metrics_router
except Exception:
    metrics_router = None
from fastapi.middleware.cors import CORSMiddleware
from fastapi import BackgroundTasks
import time
import os

from .routes.verificadores.detector_objeto import router as detector_objeto_router
from .routes.nodo_potente import router as nodo_potente_router
try:
    from .routes.version_tiendas.version_tiendas import router as version_tiendas_router
except Exception:
    version_tiendas_router = None

VERSION = "1.8.2604164"


def _corregir_esquema_archivos_openapi(schema: dict) -> None:
    """
    Parche para Swagger UI: FastAPI 0.129.1+ genera contentMediaType en lugar de format: binary.
    Swagger UI 5.x solo muestra el selector de archivos con format: binary.
    Ref: https://github.com/fastapi/fastapi/discussions/14975
    """
    def _recorrer(obj):
        if isinstance(obj, dict):
            if obj.get("contentMediaType") == "application/octet-stream":
                del obj["contentMediaType"]
                obj["format"] = "binary"
            for v in obj.values():
                _recorrer(v)
        elif isinstance(obj, list):
            for item in obj:
                _recorrer(item)

    _recorrer(schema)


app = FastAPI(
    version=VERSION,
    title="EurekaSigma Facial API",
    description="API para el manejo de biometría facial en EurekaSigma",
)

origins = [
    "http://localhost:5173",
    "https://faceticket.com.mx",
    "https://www.faceticket.com.mx",
    "https://faceticket-web.vercel.app"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=600,  # Cache preflight por 10 minutos
)

# Montar directorio de media para poder visualizar las imágenes guardadas
app.include_router(media_controller, prefix="/images", tags=["images"])
app.mount("/media", StaticFiles(directory="app/media/uploads"), name="media")

app.include_router(notificaciones_router, prefix="/api")
app.include_router(biometria_router, prefix="/api")
if biometria_v2_router is not None:
    app.include_router(biometria_v2_router, prefix="/api")
app.include_router(cronjob_router, prefix="/api")
app.include_router(estatus_router, prefix="/api")
app.include_router(boost_router, prefix="/api")
app.include_router(infra_eliminar_todo_router, prefix="/api")
if metrics_router is not None:
    app.include_router(metrics_router, prefix="/api")
app.include_router(detector_objeto_router, prefix="/api")
app.include_router(nodo_potente_router, prefix="/api")
if version_tiendas_router is not None:
    app.include_router(version_tiendas_router, prefix="/api")

biometriaFacial = BiometriaFacial()
archivoController = ArchivoController()
fotoController = FotoController()

@app.on_event("startup")
async def startup_warmup():
    try:
        # Warm-up: cargar modelos y hacer pasada dummy con imagen mínima
        import numpy as np
        import cv2
        dummy = (np.ones((160, 160, 3), dtype=np.uint8) * 127)
        temp_path = archivoController.guardarImagenCV2(dummy)
        _ = await biometriaFacial.convertirEmbedding(temp_path, algoritmo="retinaface")
        archivoController.eliminar(temp_path)
        
        # Inicializar todos los proyectos Firebase (recommend y faceticket)
        resultados_firebase = inicializar_todos_los_proyectos()
        print(f"🔥 Firebase inicializado: {resultados_firebase}")
    except Exception:
        pass


@app.on_event("shutdown")
async def shutdown_cleanup():
    """Cierra el pool de conexiones a Neon al apagar la API."""
    try:
        from .config.database import cerrar_pool
        await cerrar_pool()
    except Exception:
        pass

def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    app.openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    _corregir_esquema_archivos_openapi(app.openapi_schema)
    return app.openapi_schema


app.openapi = custom_openapi


@app.get('/')
def root(): return f"Bienvenido a EurekaSigma facial {VERSION}"

@app.get("/healthz")
def healthz(): return {"ok": True}

@app.post('/biometria/facial/verificar')
async def verificar(
    modelo: Union[str, None] = biometriaFacial.ARC_FACE, 
    archivo_1: UploadFile = File(...), 
    archivo_2: UploadFile = File(...)
):
    res = await biometriaFacial.comparar(archivo_1, archivo_2, modelo)
    return { 'res': res }

@app.post('/biometria/facial/analizar')
async def analizar(archivo: UploadFile = File(...)):
    res = await biometriaFacial.analizar(archivo, ['age', 'gender', 'race', 'emotion'])
    return { 'res': res }

@app.post('/biometria/facial/registrar')
async def registrar(
    fotos: list[UploadFile] = File(...), 
    id: str = None, 
    user_id: str = "", 
    nombre: str = ""
):
    try:
        if not user_id:
            raise HTTPException(status_code=400, detail={'mensaje': "user_id (UUID) es requerido"})
        embeddings = []
        pesos_calidad = []
        errores = []
        
        for foto in fotos:
            ruta_foto = archivoController.guardar(foto)
            representacion = await biometriaFacial.convertirEmbedding(ruta_foto)

            if 'error' in representacion: 
                errores.append(representacion['error'])
            else:
                peso, _ = fotoController.calcularPesoCalidad(ruta_foto)
                pesos_calidad.append(peso)
                embeddings.append(representacion)
                
            archivoController.eliminar(ruta_foto)
            
        if not embeddings:
            raise HTTPException(status_code=400, detail={
                'mensaje': "No se obtuvieron embeddings válidos.",
                'errores': errores
            })
        else:
            embedding_promedio = biometriaFacial.calcularPromedioPonderado(embeddings, pesos_calidad)
        
        # Guardar el embedding promedio en la base de datos (Neon)
        res = await guardar_biometria(
            id=id,
            user_id=user_id,
            nombre=nombre,
            embedding=embedding_promedio,
            count=len(embeddings)
        )
        
        return {
            'mensaje': "Registro exitoso",
            'errores': errores,
            'res': res,
            'id': id,
            'nombre': nombre,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{str(e)}")
    
@app.post('/biometria/facial/identificar')
async def identificar(foto: UploadFile = File(...), umbral: float = 0.6, algoritmo: str = "retinaface"):
    try:
        ruta_foto = archivoController.guardar(foto)
        embedding_verificacion = await biometriaFacial.convertirEmbedding(ruta_foto, algoritmo=algoritmo)
        archivoController.eliminar(ruta_foto)
        
        if 'error' in embedding_verificacion: 
            raise HTTPException(status_code=400, detail=f"ERROR: {embedding_verificacion['error']}")
        else:
            mejor_similitud = 0
            usuario_reconocido = None
            embedding = None

            usuarios = await obtener_biometrias()
            for usuario in usuarios.get("data", []):
                embedding = convertir_embedding(usuario["biometria"])
                similitud = biometriaFacial.comparar(embedding, embedding_verificacion)
                
                if similitud > mejor_similitud and similitud > umbral:
                    mejor_similitud = similitud
                    usuario_reconocido = usuario
            
            if usuario_reconocido is None: 
                return { 'mensaje': "Rostro no reconocido" }
            else:
                # Actualizar el embedding y el count en la base de datos (Neon)
                embedding = convertir_embedding(usuario_reconocido["biometria"])
                embedding_actualizado, nuevo_count = BiometriaFacial.actualizarEmbedding(
                    embedding, embedding_verificacion, usuario_reconocido.get("count", 1)
                )
                user_id_val = usuario_reconocido.get("userId") or usuario_reconocido.get("usuario")
                await guardar_biometria(
                    id=str(usuario_reconocido["id"]),
                    nombre=usuario_reconocido["nombre"],
                    user_id=str(user_id_val),
                    embedding=embedding_actualizado,
                    count=nuevo_count,
                )
                return { 'mensaje': f"Bienvenid@ {usuario_reconocido['nombre']}" }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ERROR: {str(e)}")
    
@app.get('/biometria/facial/obtener/{id}')
async def obtener(id: str = ""):
    """Obtiene biometría por user_id (UUID). id en la ruta es el user_id."""
    if not id:
        raise HTTPException(status_code=400, detail="user_id es requerido")
    res = await obtener_biometrias(user_id=id)
    data = res.get("data", [])
    
    if len(data) == 0: raise HTTPException(status_code=404, detail="Registro no encontrado")
    else:
        return data[0]
