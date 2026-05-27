"""
Configuración de conexión a PostgreSQL (Neon) para la API de biometría.
Usa la variable DATABASE_URL (misma que Face-Ticket-Web).
"""
import os
import asyncpg
from typing import Optional

_POOL: Optional[asyncpg.Pool] = None


def obtener_url_base_de_datos() -> str:
    """Obtiene DATABASE_URL desde variables de entorno."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError(
            "DATABASE_URL no está configurada. "
            "Configúrala en .env para conectar a Neon PostgreSQL."
        )
    return url


async def obtener_pool() -> asyncpg.Pool:
    """Obtiene o crea el pool de conexiones asyncpg."""
    global _POOL
    if _POOL is None:
        url = obtener_url_base_de_datos()
        _POOL = await asyncpg.create_pool(
            url,
            min_size=1,
            max_size=10,
            command_timeout=60,
        )
    return _POOL


async def cerrar_pool() -> None:
    """Cierra el pool de conexiones (para shutdown graceful)."""
    global _POOL
    if _POOL is not None:
        await _POOL.close()
        _POOL = None
