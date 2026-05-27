# Verificación DDL: tabla `biometrias` (Sprint 1 del plan fix INSERT)

**Fecha:** 2026-04-16

## Referencia Prisma (código fuente)

En Face-Ticket-Web, [`packages/database/prisma/schema.prisma`](https://github.com/) modelo `Biometria`:

- `id String @id @default(uuid())`
- Columnas opcionales: `legacyId`, `idTemporal`
- `nombre`, `biometria`, `count`, `userId`

Prisma espera que el `id` se genere en cliente **o** que exista default en PostgreSQL equivalente.

## Migraciones en este monorepo

En `packages/database/prisma/migrations` **no** aparece un archivo que cree la tabla `biometrias` (tabla probablemente creada antes del historial de migraciones incluido o vía otro proceso). Por tanto la fuente de verdad del estado real es **Neon**.

## Consultas a ejecutar en Neon (SQL Editor)

### 1. Columnas, nullability y default

```sql
SELECT column_name, data_type, column_default, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name = 'biometrias'
ORDER BY ordinal_position;
```

### 2. Interpretación esperada

- Si `id` tiene `column_default` **NULL** y `is_nullable` = `NO`, cualquier `INSERT` sin `id` fallará (error observado).
- Si `id` es `uuid` o `text`, el script opcional en `scripts/alter_biometrias_id_default.sql` documenta cómo alinear el default con Prisma.

## Conclusión Sprint 1

El error `null value en column "id"` confirma que en Neon **no** hay generación automática de `id` en el momento del INSERT usado por la API Python.

## Migración aplicable (repositorio)

- **Prisma (recomendado en CI / deploy):** en el monorepo Face-Ticket-Web, carpeta `packages/database/prisma/migrations/20260416190000_biometrias_id_default/` — ejecutar `npx prisma migrate deploy` (o el flujo del equipo) contra Neon.
- **Mismo SQL en API Python:** `ek-biometria-facial/scripts/alter_biometrias_id_default.sql` — para pegar en el SQL Editor de Neon si no aplican migraciones Prisma desde ese repo.
