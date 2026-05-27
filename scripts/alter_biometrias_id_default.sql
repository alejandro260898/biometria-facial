-- Ejecutar en Neon (SQL Editor) o vía psql contra la base del proyecto.
-- Misma lógica que Face-Ticket-Web: packages/database/prisma/migrations/20260416190000_biometrias_id_default/migration.sql

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'biometrias'
      AND column_name = 'id'
      AND data_type = 'text'
  ) THEN
    EXECUTE 'ALTER TABLE "biometrias" ALTER COLUMN "id" SET DEFAULT (gen_random_uuid()::text)';
  ELSIF EXISTS (
    SELECT 1
    FROM information_schema.columns
    WHERE table_schema = 'public'
      AND table_name = 'biometrias'
      AND column_name = 'id'
      AND data_type = 'uuid'
  ) THEN
    EXECUTE 'ALTER TABLE "biometrias" ALTER COLUMN "id" SET DEFAULT gen_random_uuid()';
  END IF;
END $$;
