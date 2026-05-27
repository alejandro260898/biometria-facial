FROM python:3.10-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgl1\
    libglib2.0-0 \
    mesa-utils \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Optimización CPU para BLAS/OpenMP
ENV OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

# Crear directorio para imágenes de prueba
RUN mkdir -p /tmp/test_images

# Crear imagen de prueba para warm-up (evita dependencia de URLs externas)
RUN python - <<'PY'
from PIL import Image
import numpy as np

# Crear una imagen sintética de 160x160 RGB con valores aleatorios
# Simula una cara para el warm-up de modelos
img_array = np.random.randint(100, 200, (160, 160, 3), dtype=np.uint8)
img = Image.fromarray(img_array)
img.save('/tmp/test_images/warmup_face.jpg')
print("✅ Imagen de prueba creada en /tmp/test_images/warmup_face.jpg")
PY

# Warm-up: predescargar modelos y detectores clave
RUN python - <<'PY'
from deepface import DeepFace

print("🔥 Iniciando warm-up de modelos...")

# Modelos de embeddings
print("  📦 Descargando ArcFace...")
DeepFace.build_model('ArcFace')
print("  📦 Descargando SFace...")
DeepFace.build_model('SFace')

# Detectores: RetinaFace (preciso) y OpenCV (rápido)
print("  🔍 Precargando RetinaFace detector...")
DeepFace.extract_faces(
  img_path='/tmp/test_images/warmup_face.jpg',
  detector_backend='retinaface', 
  enforce_detection=False, 
  align=True
)

print("  🔍 Precargando OpenCV detector...")
DeepFace.extract_faces(
  img_path='/tmp/test_images/warmup_face.jpg',
  detector_backend='opencv', 
  enforce_detection=False, 
  align=True
)

# Represent para asegurar pesos listos y flujo 'skip'
print("  🧠 Generando embedding de prueba...")
DeepFace.represent(
  img_path='/tmp/test_images/warmup_face.jpg',
  model_name='ArcFace', 
  detector_backend='skip', 
  enforce_detection=False
)

print("✅ Warm-up completado exitosamente!")
PY

# Limpiar imagen temporal
RUN rm -rf /tmp/test_images

ARG WORKERS=2
ENV WORKERS=${WORKERS}

COPY . .

# ⚠️ IMPORTANTE: Los archivos de credenciales de Firebase están en app/config/firebase/
# Se copian automáticamente con COPY . . arriba
# Ya no se usa GOOGLE_APPLICATION_CREDENTIALS porque cada proyecto se inicializa por separado

EXPOSE 8000

CMD ["sh","-c","gunicorn -k uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --workers ${WORKERS} \
  app.main:app"]



