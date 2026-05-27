# EK Biometría Facial API

![Python](https://img.shields.io/badge/Python-3.10-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688?logo=fastapi)
![Docker](https://img.shields.io/badge/Docker-Container-2496ED?logo=docker)
![Kubernetes](https://img.shields.io/badge/Kubernetes-DOKS-326CE5?logo=kubernetes)

API de reconocimiento facial basada en FastAPI para registro, verificación e identificación biométrica.  
Está optimizada para operación en Kubernetes (DigitalOcean) y soporta flujos locales con Docker Compose.

## 🚀 Stack

- Python 3.10
- FastAPI + Uvicorn
- DeepFace + FaceNet/ArcFace/SFace
- OpenCV + NumPy + Pillow
- YOLO (Ultralytics) para detección de accesorios
- PostgreSQL (Neon) vía `asyncpg`
- Firebase Admin SDK (notificaciones)
- Google Play Android Publisher API + iTunes Lookup API
- Docker / Docker Compose
- Kubernetes (DOKS) + HPA + CronJobs operativos

## ✨ Características

- Verificación facial 1:1.
- Identificación facial 1:N.
- Registro biométrico con control de calidad y umbrales.
- API v2 de biometría con mejoras de rendimiento y métricas.
- Detección de accesorios (lentes, gorras, mascarilla) con YOLO.
- Integración con base de datos externa (Neon PostgreSQL) para biometrías y métricas.
- Endpoint de versión de app en tiendas (`Google Play` y `App Store`).
- Gestión operativa de infraestructura highpower en Kubernetes.
- Envío de notificaciones push con Firebase.

## 📋 Requisitos previos

- Python 3.10+
- `pip`
- Docker y Docker Compose (para entorno local con contenedores)
- Acceso a PostgreSQL (Neon) para `DATABASE_URL`
- (Opcional) acceso a cluster Kubernetes en DigitalOcean
- (Opcional) credenciales de Firebase y Google Play para features asociadas

## ⚙️ Variables de entorno

> Usa `.env.example` como plantilla.

| Variable | Requerida | Descripción |
|---|---:|---|
| `DATABASE_URL` | Sí | URL de conexión PostgreSQL (Neon). |
| `API_KEY` | Sí (infra) | Token para endpoints administrativos de infraestructura. |
| `DIGITALOCEAN_ACCESS_TOKEN` | Sí (infra) | Token de DigitalOcean para gestión de nodos/pools. |
| `CLUSTER_ID` | Sí (infra) | ID del cluster DOKS. |
| `API_INTERNAL_URL` | Opcional | URL interna del servicio en K8s. |
| `GOOGLE_APPLICATION_CREDENTIALS_PLAY` | Sí (versiones tiendas) | Ruta del JSON de cuenta de servicio para Play API. |
| `GOOGLE_APPLICATION_CREDENTIALS` | Opcional | Ruta de credenciales Firebase Admin. |
| `BIOMETRIA_V2_ENABLED` | Opcional | Activa endpoints de biometría v2. |
| `MODEL_NAME` / `EMBEDDING_MODEL` | Opcional | Modelo de embedding (ej. ArcFace). |
| `DETECTOR_BACKEND` | Opcional | Backend de detección facial (ej. retinaface). |
| `DISTANCE_METRIC` | Opcional | Métrica de similitud/distancia. |
| `THRESHOLD` | Opcional | Umbral de aceptación para identificación. |
| `TOP2_DELTA_MIN` | Opcional | Delta mínimo entre top1 y top2. |
| `QUALITY_MIN_SCORE_ACCESS` | Opcional | Umbral mínimo de calidad para acceso. |
| `MIN_FACE_SIZE_ACCESS` | Opcional | Tamaño mínimo de rostro en acceso. |
| `BLUR_LIMIT_ACCESS` | Opcional | Límite de blur para acceso. |
| `QUALITY_MIN_SCORE_REG` | Opcional | Umbral mínimo de calidad para registro. |
| `MIN_FACE_SIZE_REG` | Opcional | Tamaño mínimo de rostro en registro. |
| `BLUR_LIMIT_REG` | Opcional | Límite de blur para registro. |
| `BRIGHTNESS_MIN` / `BRIGHTNESS_MAX` | Opcional | Rango de brillo permitido. |
| `BIOMETRIA_DEFAULT_PROFILE` | Opcional | Perfil por defecto (`acceso` / `registro`). |
| `DETECTOR_BACKEND_ACCESO` | Opcional | Detector por perfil acceso. |
| `DETECTOR_BACKEND_REGISTRO` | Opcional | Detector por perfil registro. |
| `USE_FAISS` | Opcional | Activa índice FAISS (si aplica). |
| `FAISS_NLIST` / `FAISS_NPROBE` | Opcional | Parámetros de FAISS. |
| `WARMUP_INDEX` | Opcional | Activa warm-up de índice. |
| `BIOMETRIA_MAX_WORKERS` | Opcional | Concurrencia interna de biometría. |
| `WORKERS` | Opcional | Workers de Gunicorn en contenedor. |
| `OMP_NUM_THREADS` | Opcional | Ajuste de hilos BLAS/OpenMP. |
| `LOG_LEVEL` | Opcional | Nivel de logging. |
| `ENABLE_JSON_LOGGING` | Opcional | Logging estructurado JSON. |
| `LOG_WEBHOOK_URL` | Opcional | Webhook para telemetría de eventos. |
| `METRICS_ENABLED` | Opcional | Activa métricas de biometría. |
| `METRICS_STORE_TYPE` | Opcional | Tipo de almacenamiento de métricas. |
| `METRICS_RETENTION_DAYS` | Opcional | Días de retención de métricas. |
| `ENABLE_DASHBOARD` | Opcional | Activa dashboard de métricas. |
| `DASHBOARD_AUTH_TOKEN` | Opcional | Token de acceso al dashboard. |
| `DASHBOARD_PORT` | Opcional | Puerto del dashboard. |
| `INCLUDE_RAW_SCORES` | Opcional | Incluye scores crudos en respuesta. |
| `INCLUDE_ACCEPTANCE_PERCENT` | Opcional | Incluye porcentaje de aceptación. |
| `INCLUDE_DECISION_INFO` | Opcional | Incluye metadata de decisión. |
| `SCORE_NORMALIZATION_TYPE` | Opcional | Modo de normalización de score. |
| `HP_NAMESPACE` | Opcional | Namespace para endpoint de estado infra. |
| `HP_DEPLOYMENT` | Opcional | Deployment objetivo para estado infra. |
| `HP_SERVICE` | Opcional | Service objetivo para estado infra. |
| `HP_INGRESS_HOST` | Opcional | Host ingress para chequeo. |
| `HP_HEALTH_PATH` | Opcional | Path health para chequeo ingress. |
| `HP_HEALTH_SCHEME` | Opcional | `http` o `https` para chequeo ingress. |
| `HP_HEALTH_VERIFY` | Opcional | Verificación TLS en chequeo ingress. |
| `HP_MIN_READY` | Opcional | Réplicas mínimas ready esperadas. |
| `HP_NODE_LABEL_KEY` | Opcional | Label key de nodos highpower. |
| `HP_NODE_LABEL_VALUE` | Opcional | Label value de nodos highpower. |
| `HP_TIMEOUT_S` | Opcional | Timeout en chequeos de infraestructura. |

## 🛠️ Instalación y uso local

```bash
git clone https://github.com/<tu-org>/ek-biometria-facial.git
cd ek-biometria-facial
```

```bash
cp .env.example .env
# Edita .env con tus valores reales
```

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# Linux/macOS
# source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API local:
- `http://localhost:8000/`
- `http://localhost:8000/docs`

## 🐳 Docker

### Docker build/run

```bash
docker build -t alex2698/ek-biometria-facial:v1.0.0 .
docker run --rm -p 8000:8000 --env-file .env alex2698/ek-biometria-facial:v1.0.0
```

### Docker Compose

```bash
cp docker-compose.example.yaml docker-compose.yml
docker compose up -d
docker compose logs -f
```

## ☸️ Despliegue en Kubernetes

La API está preparada para despliegue en DOKS (DigitalOcean Kubernetes), con manifiestos base en `k8s/` y soporte de autoscaling (`hpa.yaml`).  
Incluye endpoints operativos para activación/reducción de nodos highpower y programación por CronJobs.

Dominios de referencia en producción:
- `https://k8face.eurekasigma.com/`
- `http://facerecognition.eurekasigma.com:8000/`

## 📡 Endpoints principales

> La mayoría de rutas usan prefijo `/api` vía `include_router`.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/` | Health básico de bienvenida con versión. |
| GET | `/healthz` | Healthcheck de disponibilidad. |
| POST | `/biometria/facial/verificar` | Verificación facial 1:1 (ruta legacy directa en `main.py`). |
| POST | `/biometria/facial/analizar` | Análisis facial (edad, género, raza, emoción). |
| POST | `/biometria/facial/registrar` | Registro biométrico base (legacy). |
| POST | `/biometria/facial/identificar` | Identificación 1:N base (legacy). |
| GET | `/biometria/facial/obtener/{id}` | Consulta biometría por ID (legacy). |
| POST | `/api/biometria/facial/registrar_v2` | Registro biométrico versión v2. |
| POST | `/api/biometria/facial/identificar_v2` | Identificación versión v2. |
| POST | `/api/biometria/facial/cache/invalidate` | Invalida caché de embeddings. |
| POST | `/api/send-notification` | Envío de push notification vía Firebase. |
| GET | `/api/test-firebase` | Prueba de estado Firebase. |
| POST | `/api/detectar-accesorios` | Detección de accesorios con YOLO. |
| GET | `/api/latest-store-version` | Versión en Google Play / App Store. |
| POST | `/api/eventos/crear-cronjob` | Programa cronjobs de activación/desactivación. |
| DELETE | `/api/eventos/cronjob/{event_id}` | Elimina cronjobs de un evento. |
| PATCH | `/api/eventos/cronjob/{event_id}/suspender` | Suspende cronjobs de evento. |
| PATCH | `/api/eventos/cronjob/{event_id}/reactivar` | Reactiva cronjobs de evento. |
| GET | `/api/eventos/cronjobs` | Lista cronjobs activos. |
| GET | `/api/eventos/cronjob/{event_id}` | Detalle cronjobs por evento. |
| POST | `/api/nodo-potente/activar` | Activa/reescala nodo potente. |
| DELETE | `/api/nodo-potente/desactivar/{event_id}` | Desactiva nodo potente por evento. |
| GET | `/api/nodo-potente/estado` | Estado actual de nodos potentes. |
| POST | `/api/eventos/activar-por-duracion` | Activa nodo por una duración fija. |
| POST | `/api/eventos/eliminar-todos` | Limpieza total operativa de highpower. |
| GET | `/api/infra/highpower/status` | Estado integral de infraestructura. |
| GET | `/api/metrics/config` | Configuración activa de métricas. |
| GET | `/api/metrics/summary` | Resumen KPI de eventos biométricos. |
| GET | `/api/metrics/raw` | Eventos crudos de métricas. |
| GET | `/api/metrics/health` | Healthcheck del módulo métricas. |
| GET | `/api/dashboard` | Dashboard HTML de métricas. |

## 📁 Estructura del proyecto

```text
ek-biometria-facial/
├── app/
│   ├── main.py                      # Entrada FastAPI, routers y lifecycle
│   ├── config/                      # Config local de Firebase y DB
│   ├── controllers/                 # Lógica de biometría y utilidades de imagen
│   ├── routes/                      # Endpoints HTTP por dominio funcional
│   │   ├── biometria.py
│   │   ├── biometria_v2.py
│   │   ├── cronjob.py
│   │   ├── nodo_potente.py
│   │   ├── metrics.py
│   │   └── version_tiendas/
│   ├── services/                    # Acceso DB, Play Store, cronjobs, DO, Firebase
│   ├── media/                       # Gestión de archivos subidos
│   └── settings_biometria.py        # Configuración por variables de entorno
├── k8s/                             # Manifiestos para Kubernetes (deployment, hpa, service)
├── services/                        # Credenciales locales (no versionar en open source)
├── docs/                            # Documentación operativa y de despliegue
├── Dockerfile                       # Imagen principal de API
├── Dockerfile.kubectl               # Imagen con utilidades kubectl/doctl
├── docker-compose.example.yaml      # Plantilla de compose para referencia
├── requirements.txt                 # Dependencias Python
└── .env.example                     # Plantilla de configuración local
```

---

Si vas a publicar este repositorio como open source, rota inmediatamente cualquier credencial que haya estado expuesta en el historial de git y usa secretos gestionados por entorno (K8s Secrets, variables en CI/CD o vault).
