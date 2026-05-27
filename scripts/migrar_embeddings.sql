-- Migración: convertir embeddings de separador ';' a ',' en la tabla biometrias.

-- Ejecutar en Neon Console o con psql:
-- psql $DATABASE_URL -f scripts/migrar_embeddings.sql

-- 1. Ver cuántos registros se afectarán:

SELECT COUNT(*) AS registros_afectados
FROM biometrias
WHERE biometria IS NOT NULL AND biometria LIKE '%;%';

-- 2. (Opcional) Backup antes de migrar:
-- CREATE TABLE biometrias_backup AS SELECT * FROM biometrias;

-- 3. Ejecutar migración:

UPDATE biometrias
SET biometria = REPLACE(biometria, ';', ',')
WHERE biometria IS NOT NULL AND biometria LIKE '%;%';

-- 4. Verificar:

SELECT COUNT(*) AS registros_con_semicolon
FROM biometrias
WHERE biometria IS NOT NULL AND biometria LIKE '%;%';
-- Debe devolver 0
