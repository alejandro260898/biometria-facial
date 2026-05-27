#!/usr/bin/env python3
"""
Script para crear la tabla biometria_metricas en Neon PostgreSQL.
Usa DATABASE_URL del .env (o variable de entorno).
Ejecutar desde la raíz del proyecto: python scripts/crear_biometria_metricas.py
"""
import asyncio
import os
import sys

# Cargar .env si existe
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


async def main():
    try:
        import asyncpg
    except ImportError:
        print("Error: asyncpg no está instalado. Ejecuta: pip install asyncpg")
        sys.exit(1)

    url = os.getenv("DATABASE_URL")
    if not url:
        print("Error: DATABASE_URL no está configurada en .env o variables de entorno.")
        sys.exit(1)

    sql = """
    CREATE TABLE IF NOT EXISTS biometria_metricas (
        id TEXT NOT NULL DEFAULT gen_random_uuid()::text,
        fecha TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
        funcion TEXT NOT NULL DEFAULT 'Biometric Event',
        event_type TEXT NOT NULL,
        correlation_id TEXT NOT NULL,
        payload JSONB,
        client_id TEXT,
        device_model TEXT,
        app_version TEXT,

        CONSTRAINT biometria_metricas_pkey PRIMARY KEY (id)
    );
    """
    indices = [
        "CREATE INDEX IF NOT EXISTS idx_biometria_metricas_fecha ON biometria_metricas(fecha DESC);",
        "CREATE INDEX IF NOT EXISTS idx_biometria_metricas_event_type ON biometria_metricas(event_type);",
        "CREATE INDEX IF NOT EXISTS idx_biometria_metricas_funcion ON biometria_metricas(funcion);",
    ]

    try:
        conn = await asyncpg.connect(url)
        await conn.execute(sql)
        for idx_sql in indices:
            try:
                await conn.execute(idx_sql)
            except Exception as e:
                if "already exists" in str(e).lower():
                    pass
                else:
                    print(f"Advertencia al crear índice: {e}")
        await conn.close()
        print("OK: Tabla biometria_metricas creada correctamente en Neon.")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
