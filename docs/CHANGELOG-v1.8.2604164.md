# Changelog - v1.8.2604164

**Fecha:** 2026-04-16

## Ajuste de política (id biométrico)

- El `id` en `INSERT` lo genera **solo PostgreSQL** (`DEFAULT` aplicado en Neon vía migración Prisma `20260416190000_biometrias_id_default`).
- La API vuelve a insertar solo `(nombre, biometria, count, user_id)` y lee el `id` con `RETURNING id`.
