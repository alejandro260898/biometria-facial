"""
Endpoints para consultar la versión más reciente de la app en Google Play y App Store.
Ruta: GET /api/latest-store-version

Siempre responde 200. Si una plataforma falla, su campo de versión es null
y android_error / ios_error contienen el mensaje descriptivo del problema.
"""
import logging
from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ...services.version_tiendas_service import obtener_versiones_tiendas

logger = logging.getLogger(__name__)

router = APIRouter(tags=["version-tiendas"])


@router.get("/latest-store-version")
def obtener_ultima_version_tiendas():
    """
    Devuelve la versión más reciente de la app publicada en Google Play (Android)
    y App Store (iOS).

    La respuesta siempre es HTTP 200 para que la app Flutter pueda comparar versiones
    incluso si una de las plataformas falla. Los errores parciales se reportan en
    android_error e ios_error.

    Respuesta exitosa:
    {
        "android_version": "1.2.2602139",
        "android_version_code": 122602139,
        "android_error": null,
        "ios_version": "1.2.2601231",
        "ios_error": null
    }

    Respuesta con error parcial (ejemplo fallo Android):
    {
        "android_version": null,
        "android_version_code": null,
        "android_error": "Error al consultar Google Play Publisher API: ...",
        "ios_version": "1.2.2601231",
        "ios_error": null
    }
    """
    logger.info("Solicitud recibida: GET /api/latest-store-version")

    versiones = obtener_versiones_tiendas()

    return JSONResponse(status_code=200, content=versiones)
