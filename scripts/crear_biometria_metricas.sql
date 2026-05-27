-- Crear tabla biometria_metricas para métricas de eventos biométricos.
-- Ejecutar en Neon Console o con: psql $DATABASE_URL -f scripts/crear_biometria_metricas.sql
-- Compatible con el esquema de Prisma (Face-Ticket-Web) y con el servicio biometria_metricas_neon.py.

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

-- Índices para consultas frecuentes (dashboard, filtros por fecha y tipo)
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_fecha ON biometria_metricas(fecha DESC);
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_event_type ON biometria_metricas(event_type);
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_funcion ON biometria_metricas(funcion);
