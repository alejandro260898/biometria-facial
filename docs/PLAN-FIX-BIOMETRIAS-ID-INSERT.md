# Plan: corrección `id` NULL en `biometrias` (INSERT)

**Estado:** implementado en API (INSERT con `id` explícito); verificación DDL y SQL opcional en repo.

## Problema

`null value in column "id" of relation "biometrias" violates not-null constraint` al registrar biometría nueva: el `INSERT` no enviaba `id` y Neon no aplicaba default en esa columna.

## Solución aplicada

- **Neon:** migración Prisma `20260416190000_biometrias_id_default` aplicada con `prisma migrate deploy` (DEFAULT en `id` según tipo `text` o `uuid`).
- **API:** [`app/services/biometria_neon.py`](../app/services/biometria_neon.py) — INSERT solo `(nombre, biometria, count, user_id)`; el `id` lo asigna la base de datos.

## Base de datos (opcional)

- Consultas: [`VERIFICACION-BIOMETRIAS-DDL.md`](./VERIFICACION-BIOMETRIAS-DDL.md)
- Script opcional para `DEFAULT` en Neon: [`scripts/alter_biometrias_id_default.sql`](../scripts/alter_biometrias_id_default.sql)

## Pruebas sugeridas

1. Usuario sin fila en `biometrias` → POST registro → fila creada con `id` no nulo.
2. Usuario con `id` existente → UPDATE sin cambiar el contrato.
