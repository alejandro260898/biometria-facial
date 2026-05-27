# Contexto: API de Biometría Facial y Migración a Neon

## Resumen ejecutivo

La API de biometría facial (`ek-biometria-facial`) es un servicio Python con FastAPI que procesa rostros, genera embeddings y los persiste. **Migrada a PostgreSQL Neon**, que es el backend del ecosistema Face-Ticket.

---

## Arquitectura actual

### Dos nodos con dominios distintos

| Función   | Dominio                                      | Uso                                                                 |
|-----------|-----------------------------------------------|---------------------------------------------------------------------|
| **Registro** | `http://facerecognition.eurekasigma.com:8000` | Servidor económico; la latencia no es crítica en el registro        |
| **Identificar** | `https://k8face.eurekasigma.com`               | Cluster Kubernetes que escala a nodos potentes el día del evento   |

### Endpoints principales

1. **Registro** (`POST /api/biometria/facial/registrar_v2`)
   - Recibe: 5 fotografías, `usuario` (UUID), `nombre`, `id` (opcional para actualizar)
   - Procesa cada foto con DeepFace, genera embedding, valida calidad
   - Calcula centroide ponderado de los embeddings válidos
   - Guarda en base de datos: `nombre`, `biometria` (embedding), `userId` (UUID), `count`

2. **Identificar** (`POST /api/biometria/facial/identificar_v2`)
   - Recibe: 1 fotografía
   - Genera embedding de la foto
   - Busca el embedding más cercano en la galería (similitud coseno)
   - Si supera umbral y margen top1-top2: devuelve datos del usuario reconocido
   - Sirve para verificar que el usuario tenga boleto en el evento

---

## Decisiones de migración (confirmadas)

### 1. Usuario: solo `User.id` (UUID)

- **Ya no se usa** `User.legacyId` (int).
- La API recibe siempre `user_id` (UUID) directamente.
- Los usuarios nuevos llegarán con UUID; no hay mapeo legacy.

### 2. Formato del embedding: separador `,` (coma)

- **Antes**: `"[0.1;0.2;0.3;...]"` (separador `;`)
- **Ahora**: `"[0.1,0.2,0.3,...]"` (separador `,`)
- **Migración de datos**: Script o migración para convertir los registros existentes de `;` a `,`.

### 3. Métricas: migrar a Neon

- Las métricas de eventos biométricos (EurekaAcLog) se migran a Neon.
- Crear modelo o tabla en Neon si no existe (ej. `biometria_logs` o `biometria_metricas`).

### 4. Conexión

- Usar la misma variable `DATABASE_URL` que Face-Ticket-Web.

---

## Base de datos destino (Neon)

### Tabla `biometrias` (ya existe)

| Campo | Tipo | Uso |
|-------|------|-----|
| `id` | UUID | PK |
| `legacy_id` | BigInt? | Opcional, histórico |
| `id_temporal` | String? | Opcional |
| `nombre` | String? | Nombre del usuario |
| `biometria` | Text? | Embedding con separador `,` |
| `count` | Int? | Cantidad de fotos usadas |
| `user_id` | UUID | FK a `users.id` |

### Tabla `biometria_metricas` (para métricas)

- **Modelo Prisma**: `BiometriaMetricas`
- **Campos**: `id`, `fecha`, `funcion`, `event_type`, `correlation_id`, `payload` (JSON), `client_id`, `device_model`, `app_version`
- Sustituye `EurekaAcLog` para eventos biométricos.

**Crear la tabla si no existe:**
```bash
# Opción 1: Script Python (usa DATABASE_URL de .env)
python scripts/crear_biometria_metricas.py

# Opción 2: SQL directo en Neon Console o con psql
psql $DATABASE_URL -f scripts/crear_biometria_metricas.sql
```

---

## Rutas necesarias para la API de biometría

| Operación | Uso |
|-----------|-----|
| **Crear** | `registrar_v2` guarda nuevo embedding |
| **Leer** | `identificar_v2` carga toda la galería; `obtener_biometrias(user_id)` |
| **Actualizar** | `registrar_v2` con `id` para actualizar; `identificar_v2` actualiza embedding al reconocer |
| **Eliminar** | Eliminar biometría cuando el usuario lo solicite |

---

## Consumidores

1. **App Flutter (FaceticketApp)**
   - Registro: envía 5 fotos a `registrar_v2` con `user_id` (UUID) y `nombre`
   - Sección amigos/familiares/sugerencias: consulta quién ya registró biometría

2. **Backend Face-Ticket-Web**
   - Rutas `/api/biometrias` (GET, POST, PATCH, DELETE) con autenticación
   - La API de biometría Python escribe/lee directamente en Neon

---

## Tareas de implementación

1. Conectar la API Python a PostgreSQL Neon (asyncpg o SQLAlchemy async) con `DATABASE_URL`
2. Implementar servicio de acceso a `biometrias` (CRUD) usando `user_id` (UUID)
3. Cambiar `convertir_embedding` para usar separador `,` (y mantener compatibilidad con `;` durante migración)
4. Actualizar `guardar_biometria` y `obtener_biometrias` para Neon
5. Crear modelo `BiometriaMetricas` en Prisma y migrar `guardar_metrica` / `obtener_metricas` a Neon
6. Script de migración: convertir embeddings existentes de `;` a `,` en la tabla `biometrias` (SQL o script Python)
7. Actualizar la app Flutter para enviar `user_id` (UUID) en lugar de `usuario` (legacy_id) — incluido en esta migración

---

## Alcance de la migración

- **API Python (ek-biometria-facial)**: Conexión a Neon, CRUD biometrías, CRUD métricas, formato embedding con `,`
- **Prisma (Face-Ticket-Web)**: Modelo `BiometriaMetricas`, migración de esquema
- **App Flutter (FaceticketApp)**: Actualizar llamadas a `registrar_v2` para enviar `user_id` (UUID)

---

## Migración de embeddings (; → ,)

Para convertir embeddings existentes de separador `;` a `,`:

1. **Script Python** (recomendado):
   ```bash
   python scripts/migrar_embeddings_semicolon_to_comma.py --dry-run  # Simular
   python scripts/migrar_embeddings_semicolon_to_comma.py             # Ejecutar
   ```

2. **Script SQL** (ejecución manual en Neon Console):
   ```bash
   psql $DATABASE_URL -f scripts/migrar_embeddings.sql
   ```

---

## Umbrales de calidad para registro

El endpoint `registrar_v2` valida la nitidez y el brillo de cada foto **antes** del preprocesamiento (para evitar falsos rechazos por el filtro bilateral). Las siguientes variables de entorno permiten ajustar los umbrales:

| Variable | Default | Descripción | Cuándo ajustar |
|----------|---------|-------------|----------------|
| `BLUR_LIMIT_REG` | 15 | Varianza Laplaciana mínima (nitidez). Imágenes con varianza menor se rechazan. | Subir a 25–40 si quieres ser más estricto (entornos controlados, cámaras profesionales). |
| `QUALITY_MIN_SCORE_REG` | 0.10 | Score de calidad mínimo (0–1) para aceptar la foto. | Subir a 0.15–0.30 si quieres ser más estricto. |
| `BRIGHTNESS_MIN` | 40 | Brillo mínimo (canal L). Fotos muy oscuras se rechazan. | Ajustar si hay muchas fotos subexpuestas o en entornos con poca luz. |
| `BRIGHTNESS_MAX` | 220 | Brillo máximo (canal L). Fotos muy claras se rechazan. | Ajustar si hay muchas fotos sobreexpuestas. |

**Nota:** Los valores por defecto (15 y 0.10) están pensados para ser inclusivos con móviles típicos (gama media/baja), donde la compresión JPEG y la nitidez suelen ser menores que en cámaras de gama alta. Si tu público usa principalmente dispositivos de alta gama o entornos controlados, puedes subir los umbrales vía `.env` para mayor exigencia.

---

## Referencias

- Schema Prisma: `Face-Ticket-Web/packages/database/prisma/schema.prisma`
- Servicio: `ek-biometria-facial/app/services/biometria_db.py`
- Rutas v2: `ek-biometria-facial/app/routes/biometria_v2.py`
- Scripts de migración: `ek-biometria-facial/scripts/`
