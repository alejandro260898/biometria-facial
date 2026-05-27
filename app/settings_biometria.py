import os
from typing import Literal


def _get_bool(env_name: str, default: bool) -> bool:
    val = os.getenv(env_name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y", "on"}


# Perfiles soportados
PerfilName = Literal["acceso", "registro"]


class BiometriaSettings:
    # Feature toggle
    BIOMETRIA_V2_ENABLED: bool = _get_bool("BIOMETRIA_V2_ENABLED", True)

    # Modelo y detector por defecto (overridable por parámetros de API)
    MODEL_NAME: str = os.getenv("MODEL_NAME", os.getenv("EMBEDDING_MODEL", "ArcFace"))
    DETECTOR_BACKEND: str = os.getenv("DETECTOR_BACKEND", "retinaface")

    # Métrica y decisión
    DISTANCE_METRIC: str = os.getenv("DISTANCE_METRIC", "cosine")
    THRESHOLD: float = float(os.getenv("THRESHOLD", "0.80"))
    TOP2_DELTA_MIN: float = float(os.getenv("TOP2_DELTA_MIN", "0.04"))

    # Calidad (acceso)
    QUALITY_MIN_SCORE_ACCESS: float = float(os.getenv("QUALITY_MIN_SCORE_ACCESS", "0"))
    MIN_FACE_SIZE_ACCESS: int = int(os.getenv("MIN_FACE_SIZE_ACCESS", "120"))
    BLUR_LIMIT_ACCESS: float = float(os.getenv("BLUR_LIMIT_ACCESS", "10"))

    # Calidad (registro) - valores inclusivos para móviles típicos (no solo gama alta)
    QUALITY_MIN_SCORE_REG: float = float(os.getenv("QUALITY_MIN_SCORE_REG", "0.10"))
    MIN_FACE_SIZE_REG: int = int(os.getenv("MIN_FACE_SIZE_REG", "140"))
    BLUR_LIMIT_REG: float = float(os.getenv("BLUR_LIMIT_REG", "15"))

    # Brillo (canal L), se usa como referencia orientativa
    BRIGHTNESS_MIN: int = int(os.getenv("BRIGHTNESS_MIN", "40"))
    BRIGHTNESS_MAX: int = int(os.getenv("BRIGHTNESS_MAX", "220"))

    # Índice (FAISS opcional)
    USE_FAISS: bool = _get_bool("USE_FAISS", False)
    FAISS_NLIST: int = int(os.getenv("FAISS_NLIST", "0"))  # 0 => Flat
    FAISS_NPROBE: int = int(os.getenv("FAISS_NPROBE", "0"))
    WARMUP_INDEX: bool = _get_bool("WARMUP_INDEX", True)

    # Concurrencia
    MAX_WORKERS: int = int(os.getenv("BIOMETRIA_MAX_WORKERS", "4"))

    # Perfil por defecto
    DEFAULT_PROFILE: PerfilName = os.getenv("BIOMETRIA_DEFAULT_PROFILE", "acceso")  # type: ignore

    # Mapping rápido de perfiles a detector y límites
    PROFILES = {
        "acceso": {
            "detector": os.getenv("DETECTOR_BACKEND_ACCESO", "retinaface"),
            "min_face": MIN_FACE_SIZE_ACCESS,
            "blur_limit": BLUR_LIMIT_ACCESS,
            "quality_min": QUALITY_MIN_SCORE_ACCESS,
        },
        "registro": {
            "detector": os.getenv("DETECTOR_BACKEND_REGISTRO", "retinaface"),
            "min_face": MIN_FACE_SIZE_REG,
            "blur_limit": BLUR_LIMIT_REG,
            "quality_min": QUALITY_MIN_SCORE_REG,
        },
    }

    # ============================================================================
    # CONFIGURACIÓN DE MÉTRICAS Y DASHBOARD
    # ============================================================================
    
    # Almacenamiento de métricas
    METRICS_ENABLED: bool = _get_bool("METRICS_ENABLED", True)
    METRICS_STORE_TYPE: str = os.getenv("METRICS_STORE_TYPE", "api_db")  # api_db (usar tu API)
    METRICS_RETENTION_DAYS: int = int(os.getenv("METRICS_RETENTION_DAYS", "30"))
    
    # Logging estructurado
    ENABLE_JSON_LOGGING: bool = _get_bool("ENABLE_JSON_LOGGING", True)
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    
    # Dashboard
    ENABLE_DASHBOARD: bool = _get_bool("ENABLE_DASHBOARD", True)
    DASHBOARD_AUTH_TOKEN: str = os.getenv("DASHBOARD_AUTH_TOKEN", "")
    DASHBOARD_PORT: int = int(os.getenv("DASHBOARD_PORT", "8001"))
    
    # Campos adicionales en respuestas (retrocompatibles)
    INCLUDE_RAW_SCORES: bool = _get_bool("INCLUDE_RAW_SCORES", True)
    INCLUDE_ACCEPTANCE_PERCENT: bool = _get_bool("INCLUDE_ACCEPTANCE_PERCENT", True)
    INCLUDE_DECISION_INFO: bool = _get_bool("INCLUDE_DECISION_INFO", True)
    
    # Configuración de normalización
    SCORE_NORMALIZATION_TYPE: str = os.getenv("SCORE_NORMALIZATION_TYPE", "similarity")  # similarity, distance
    ACCEPTANCE_PERCENT_DISCLAIMER: str = (
        "No es probabilidad calibrada; es un indicador para comparación rápida durante pilotos. "
        "Se calibrará después con datos etiquetados."
    )


settings = BiometriaSettings()


