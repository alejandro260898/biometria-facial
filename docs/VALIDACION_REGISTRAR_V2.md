# Validación: Corrección de calidad en registrar_v2

Pasos para validar que la corrección de falsos rechazos por `low_quality` funciona correctamente.

## Requisitos previos

- API en ejecución (`uvicorn app.main:app` o equivalente)
- Imágenes de prueba (5 nítidas que antes fallaban, 1 borrosa)
- Cliente HTTP (curl, Postman) o app Flutter

---

## Tarea 3.1: Prueba manual con imágenes de referencia

1. Iniciar la API:
   ```bash
   cd ek-biometria-facial
   uvicorn app.main:app --reload
   ```

2. Ejecutar `registrar_v2` con las 5 imágenes que antes fallaban por `low_quality`:
   ```bash
   curl -X POST "http://localhost:8000/api/biometria/facial/registrar_v2" \
     -F "fotos=@imagen1.jpg" \
     -F "fotos=@imagen2.jpg" \
     -F "fotos=@imagen3.jpg" \
     -F "fotos=@imagen4.jpg" \
     -F "fotos=@imagen5.jpg" \
     -F "user_id=UUID_DE_PRUEBA" \
     -F "nombre=Usuario Prueba"
   ```

3. **Criterio de aceptación:** El registro debe completarse correctamente (HTTP 200) sin errores `low_quality`. Revisar que las métricas (`blur`, `score`) en los errores (si los hay) sean coherentes.

---

## Tarea 3.2: Prueba con imagen genuinamente borrosa

1. Usar una imagen desenfocada o de baja calidad (por ejemplo, foto movida o muy pixelada).

2. Enviar al endpoint `registrar_v2`:
   ```bash
   curl -X POST "http://localhost:8000/api/biometria/facial/registrar_v2" \
     -F "fotos=@imagen_borrosa.jpg" \
     -F "user_id=UUID_DE_PRUEBA" \
     -F "nombre=Usuario Prueba"
   ```

3. **Criterio de aceptación:** El endpoint debe rechazar con `reason: "low_quality"` en el detalle del error (HTTP 400).

---

## Tarea 3.3: Prueba desde Flutter

1. Abrir la app FaceticketApp.
2. Navegar al flujo de registro de biometría.
3. Tomar o seleccionar 5 fotos del rostro.
4. Completar el registro.

5. **Criterio de aceptación:** El registro y la identificación funcionan de extremo a extremo sin rechazos falsos por calidad.

---

## Resumen de cambios implementados

- **Sprint 1:** La evaluación de calidad (`_check_quality`) ahora se ejecuta sobre `face_raw` (rostro original) **antes** del preprocesamiento (bilateralFilter, normalize), evitando falsos rechazos por reducción de varianza Laplaciana.
- **Sprint 2:** Umbrales documentados en `.env.example` y `CONTEXTO_API_BIOMETRIA_NEON.md` (`BLUR_LIMIT_REG`, `QUALITY_MIN_SCORE_REG`, `BRIGHTNESS_MIN`, `BRIGHTNESS_MAX`).
