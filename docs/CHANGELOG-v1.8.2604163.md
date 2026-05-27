# Changelog - v1.8.2604163

**Fecha:** 2026-04-16

## Correcciones

- **INSERT `biometrias`:** se envía siempre un `id` UUID generado en la API (`guardar_biometria_neon`), evitando el error `null value in column "id"` cuando PostgreSQL no tiene `DEFAULT` en esa columna.
- **Documentación:** `docs/VERIFICACION-BIOMETRIAS-DDL.md`, `docs/PLAN-FIX-BIOMETRIAS-ID-INSERT.md` y script opcional `scripts/alter_biometrias_id_default.sql` para alinear Neon con Prisma si se desea default en BD.
