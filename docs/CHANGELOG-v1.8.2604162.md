# Changelog - v1.8.2604162

**Fecha:** 2026-04-16

## Correcciones

- **Persistencia `registrar_v2`:** los errores de PostgreSQL al hacer `INSERT`/`UPDATE` en `biometrias` ya no se silencian; se propagan y se responde con HTTP 4xx/5xx y detalle (`user_id`, si venía `id` de biometría, mensaje PostgreSQL cuando aplica).
- **Neon `guardar_biometria_neon`:** eliminado el retorno `{"error": ...}` que ocultaba fallos; `UPDATE` sin filas afectadas lanza `ErrorPersistenciaBiometria`.

## EurekaSmart (dependencia móvil)

- Calibración de umbrales de brillo/nitidez en `image_cality.dart` y apagado explícito del flash de cámara tras `initialize()` en `camera.service.dart`.
