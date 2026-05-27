#!/usr/bin/env node
/**
 * Script para crear la tabla biometria_metricas en Neon PostgreSQL.
 * Usa DATABASE_URL del .env. Ejecutar: node scripts/crear_biometria_metricas.mjs
 * Requiere: npm install pg (o npx pg)
 */
import { readFileSync, existsSync } from 'fs';
import { fileURLToPath } from 'url';
import { dirname, join } from 'path';

const __dirname = dirname(fileURLToPath(import.meta.url));
const rootDir = join(__dirname, '..');

// Cargar .env manualmente
function loadEnv() {
  const envPath = join(rootDir, '.env');
  if (existsSync(envPath)) {
    const content = readFileSync(envPath, 'utf8');
    for (const line of content.split('\n')) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const eqIdx = trimmed.indexOf('=');
      if (eqIdx > 0) {
        const key = trimmed.slice(0, eqIdx).trim();
        let val = trimmed.slice(eqIdx + 1).trim();
        if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
          val = val.slice(1, -1);
        }
        if (!process.env[key]) process.env[key] = val;
      }
    }
  }
}
loadEnv();

const url = process.env.DATABASE_URL;
if (!url) {
  console.error('Error: DATABASE_URL no está configurada en .env');
  process.exit(1);
}

const sql = `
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
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_fecha ON biometria_metricas(fecha DESC);
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_event_type ON biometria_metricas(event_type);
CREATE INDEX IF NOT EXISTS idx_biometria_metricas_funcion ON biometria_metricas(funcion);
`;

async function main() {
  let pg;
  try {
    pg = await import('pg');
  } catch {
    console.error('Instalando pg... Ejecuta: npm install pg');
    process.exit(1);
  }
  const { Client } = pg;
  const client = new Client({ connectionString: url });
  try {
    await client.connect();
    await client.query(sql);
    console.log('OK: Tabla biometria_metricas creada correctamente en Neon.');
  } catch (e) {
    console.error('Error:', e.message);
    process.exit(1);
  } finally {
    await client.end();
  }
}

main();
