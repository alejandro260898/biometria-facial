"""
Endpoints para el envío de notificaciones push usando Firebase Cloud Messaging
Soporta múltiples proyectos Firebase (recommend y faceticket)
"""
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from typing import Optional, Dict
from firebase_admin import messaging
import logging

from ...services.firebase_manager import (
    enviar_notificacion,
    obtener_info_proyectos,
    APPS_PERMITIDAS
)

router = APIRouter(tags=["notifications"])
logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════
# MODELOS
# ════════════════════════════════════════════════════════════════

class NotificationContent(BaseModel):
    """Contenido de la notificación"""
    title: str = Field(..., min_length=1, max_length=100)
    body: str = Field(..., min_length=1, max_length=500)


class NotificationRequest(BaseModel):
    """Request para enviar notificación"""
    token: str = Field(..., description="Token FCM del dispositivo")
    notification: NotificationContent
    data: Optional[Dict[str, str]] = Field(default_factory=dict)
    
    @field_validator('token')
    @classmethod
    def validar_token(cls, v: str) -> str:
        """Valida que el token no esté vacío"""
        if not v or not v.strip():
            raise ValueError("El token FCM no puede estar vacío")
        return v.strip()


class NotificationResponse(BaseModel):
    """Response del envío de notificación"""
    success: bool
    messageId: Optional[str] = None
    error: Optional[str] = None
    app: Optional[str] = None


# ════════════════════════════════════════════════════════════════
# FUNCIONES AUXILIARES
# ════════════════════════════════════════════════════════════════

def manejar_error_token_invalido(token: str) -> HTTPException:
    """Maneja el error de token inválido"""
    logger.warning(f'⚠️ Token inválido o no registrado: {token[:20]}...')
    return HTTPException(
        status_code=400,
        detail={
            'error': 'Token inválido o expirado. El dispositivo debe registrarse nuevamente.',
            'token_invalid': True
        }
    )


def manejar_error_sender_mismatch() -> HTTPException:
    """Maneja el error de token de otro proyecto"""
    logger.error('❌ Error: El token pertenece a otro proyecto Firebase')
    return HTTPException(
        status_code=400,
        detail={
            'error': 'El token FCM pertenece a otro proyecto Firebase. Verifica la configuración.',
            'sender_mismatch': True
        }
    )


def manejar_error_apns(error: Exception) -> HTTPException:
    """Maneja el error de autenticación APNs (iOS)"""
    logger.error(f'❌ Error de autenticación APNs (iOS): {str(error)}')
    return HTTPException(
        status_code=500,
        detail={
            'error': f'Error de autenticación con APNs (iOS). Verifica el certificado APNs en Firebase Console: {str(error)}',
            'apns_auth_error': True
        }
    )


def manejar_error_generico(error: Exception, app: str) -> HTTPException:
    """Maneja errores genéricos con detección de OAuth"""
    error_msg = str(error)
    logger.error(f'❌ Error enviando notificación a {app}: {error_msg}')
    
    if 'authentication credential' in error_msg.lower() or 'oauth' in error_msg.lower():
        return HTTPException(
            status_code=500,
            detail={
                'error': f'Error de autenticación OAuth. Verifica que el Service Account tenga el rol "Firebase Cloud Messaging API Admin". Detalle: {error_msg}',
                'oauth_error': True,
                'app': app
            }
        )
    
    return HTTPException(
        status_code=500,
        detail={'error': error_msg, 'app': app}
    )


# ════════════════════════════════════════════════════════════════
# ENDPOINTS
# ════════════════════════════════════════════════════════════════

@router.post("/send-notification", response_model=NotificationResponse)
async def send_notification(
    request: NotificationRequest,
    app: str = Query(
        default="recommend",
        description="Aplicación destino de la notificación",
        examples=["recommend", "faceticket"]
    )
):
    """
    Envía una notificación push a un dispositivo (Android e iOS)
    
    Args:
        request: Datos de la notificación (token, título, cuerpo, datos opcionales)
        app: Aplicación destino ('recommend' por defecto o 'faceticket')
    
    Returns:
        NotificationResponse con el resultado del envío
    """
    # Validar que la app sea permitida
    if app not in APPS_PERMITIDAS:
        raise HTTPException(
            status_code=400,
            detail={
                'error': f"App '{app}' no es válida. Apps permitidas: {', '.join(APPS_PERMITIDAS)}",
                'apps_permitidas': APPS_PERMITIDAS
            }
        )
    
    try:
        # Enviar notificación usando el servicio
        message_id = enviar_notificacion(
            app=app,
            token=request.token,
            titulo=request.notification.title,
            cuerpo=request.notification.body,
            datos=request.data
        )
        
        return NotificationResponse(
            success=True,
            messageId=message_id,
            app=app
        )
        
    except messaging.UnregisteredError:
        raise manejar_error_token_invalido(request.token)
    
    except messaging.SenderIdMismatchError:
        raise manejar_error_sender_mismatch()
    
    except messaging.ThirdPartyAuthError as e:
        raise manejar_error_apns(e)
    
    except ValueError as e:
        # Error de validación del servicio (app no inicializada, etc.)
        raise HTTPException(
            status_code=503,
            detail={
                'error': str(e),
                'app': app,
                'firebase_error': True
            }
        )
    
    except Exception as e:
        raise manejar_error_generico(e, app)


@router.get("/test-firebase")
async def test_firebase():
    """
    Verifica el estado de todos los proyectos Firebase configurados
    y proporciona diagnóstico completo
    """
    info_proyectos = obtener_info_proyectos()
    
    return {
        'proyectos': info_proyectos,
        'apps_permitidas': APPS_PERMITIDAS,
        'pasos_para_ios': {
            '1': 'Verifica que el proyecto Firebase tenga APNs configurado',
            '2': 'En Firebase Console → Configuración → Cloud Messaging → Sube el certificado APNs o usa clave de autenticación APNs',
            '3': 'Asegúrate que el Service Account tenga el rol "Firebase Cloud Messaging API Admin" en IAM',
            '4': 'Habilita la API "Firebase Cloud Messaging" en Google Cloud Console'
        }
    }
